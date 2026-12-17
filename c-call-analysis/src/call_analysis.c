#include "call_analysis.h"

#include <limits.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>

struct ta_analyzer {
    ta_summary summary;
};

static size_t ta_rsrp_band_for(int16_t value)
{
    if (value < -115) return 0U;
    if (value < -105) return 1U;
    if (value < -95) return 2U;
    if (value < -85) return 3U;
    if (value < -75) return 4U;
    return 5U;
}

static size_t ta_rsrq_band_for(int16_t value)
{
    if (value < -16) return 0U;
    if (value < -13) return 1U;
    if (value < -10) return 2U;
    if (value < -7) return 3U;
    return 4U;
}

static bool ta_increment_would_overflow(uint64_t value)
{
    return value == UINT64_MAX;
}

static bool ta_sum_would_overflow(int64_t sum, int16_t value)
{
    if (value > 0 && sum > INT64_MAX - (int64_t)value) return true;
    if (value < 0 && sum < INT64_MIN - (int64_t)value) return true;
    return false;
}

static uint64_t *ta_selected_count(ta_outcome_counts *counts, uint8_t is_drop)
{
    return is_drop != 0U ? &counts->drop_labeled : &counts->non_drop;
}

ta_analyzer *ta_analyzer_create(void)
{
    return (ta_analyzer *)calloc(1U, sizeof(ta_analyzer));
}

void ta_analyzer_destroy(ta_analyzer *analyzer)
{
    free(analyzer);
}

ta_status ta_analyzer_reset(ta_analyzer *analyzer)
{
    if (analyzer == NULL) return TA_STATUS_INVALID_ARGUMENT;
    memset(&analyzer->summary, 0, sizeof(analyzer->summary));
    return TA_STATUS_OK;
}

static ta_status ta_add_one_event(ta_analyzer *analyzer, const ta_event *event)
{
    ta_summary *summary;
    ta_rat_group *rat_group = NULL;
    ta_outcome_counts *outcome_counts;
    uint64_t *outcome_count;
    size_t rat_index;
    size_t rsrp_band = 0U;
    size_t rsrq_band = 0U;
    uint64_t *rsrp_count = NULL;
    uint64_t *rsrq_count = NULL;
    int64_t *rsrp_sum = NULL;
    int64_t *rsrq_sum = NULL;

    if (analyzer == NULL || event == NULL) return TA_STATUS_INVALID_ARGUMENT;
    if (event->is_drop > 1U || event->rat_handover > 1U || event->has_signal > 1U ||
        event->disconnect_rat < 0) {
        return TA_STATUS_INVALID_EVENT;
    }
    if (event->has_signal != 0U &&
        (event->rsrp_dbm < -200 || event->rsrp_dbm > 0 ||
         event->rsrq_db < -100 || event->rsrq_db > 0)) {
        return TA_STATUS_INVALID_EVENT;
    }

    summary = &analyzer->summary;

    for (rat_index = 0U; rat_index < summary->disconnect_rat_group_count; ++rat_index) {
        if (summary->disconnect_rat_groups[rat_index].disconnect_rat == event->disconnect_rat) {
            rat_group = &summary->disconnect_rat_groups[rat_index];
            break;
        }
    }
    if (rat_group == NULL) {
        if (summary->disconnect_rat_group_count >= TA_MAX_DISCONNECT_RAT_GROUPS) {
            return TA_STATUS_TOO_MANY_RAT_CODES;
        }
        rat_group = &summary->disconnect_rat_groups[summary->disconnect_rat_group_count];
    }

    if (ta_increment_would_overflow(summary->total_events)) return TA_STATUS_COUNTER_OVERFLOW;
    if (event->is_drop != 0U) {
        if (ta_increment_would_overflow(summary->drop_labeled_events)) return TA_STATUS_COUNTER_OVERFLOW;
    } else if (ta_increment_would_overflow(summary->non_drop_events)) {
        return TA_STATUS_COUNTER_OVERFLOW;
    }

    outcome_counts = &summary->by_handover[event->rat_handover];
    outcome_count = ta_selected_count(outcome_counts, event->is_drop);
    if (ta_increment_would_overflow(*outcome_count)) return TA_STATUS_COUNTER_OVERFLOW;

    outcome_counts = &rat_group->outcomes;
    outcome_count = ta_selected_count(outcome_counts, event->is_drop);
    if (ta_increment_would_overflow(*outcome_count)) return TA_STATUS_COUNTER_OVERFLOW;

    if (event->has_signal != 0U) {
        rsrp_band = ta_rsrp_band_for(event->rsrp_dbm);
        rsrq_band = ta_rsrq_band_for(event->rsrq_db);

        outcome_count = ta_selected_count(&summary->by_rsrp_band[rsrp_band], event->is_drop);
        if (ta_increment_would_overflow(*outcome_count)) return TA_STATUS_COUNTER_OVERFLOW;
        outcome_count = ta_selected_count(&summary->by_rsrq_band[rsrq_band], event->is_drop);
        if (ta_increment_would_overflow(*outcome_count)) return TA_STATUS_COUNTER_OVERFLOW;

        if (event->is_drop != 0U) {
            rsrp_count = &summary->rsrp_count_drop;
            rsrq_count = &summary->rsrq_count_drop;
            rsrp_sum = &summary->rsrp_sum_drop_dbm;
            rsrq_sum = &summary->rsrq_sum_drop_db;
        } else {
            rsrp_count = &summary->rsrp_count_non_drop;
            rsrq_count = &summary->rsrq_count_non_drop;
            rsrp_sum = &summary->rsrp_sum_non_drop_dbm;
            rsrq_sum = &summary->rsrq_sum_non_drop_db;
        }

        if (ta_increment_would_overflow(*rsrp_count) || ta_increment_would_overflow(*rsrq_count) ||
            ta_sum_would_overflow(*rsrp_sum, event->rsrp_dbm) ||
            ta_sum_would_overflow(*rsrq_sum, event->rsrq_db)) {
            return TA_STATUS_COUNTER_OVERFLOW;
        }
    }

    /* All validation and overflow checks are complete; update state atomically. */
    if (rat_index == summary->disconnect_rat_group_count) {
        rat_group->disconnect_rat = event->disconnect_rat;
        ++summary->disconnect_rat_group_count;
    }
    ++summary->total_events;
    if (event->is_drop != 0U) ++summary->drop_labeled_events;
    else ++summary->non_drop_events;

    ++*ta_selected_count(&summary->by_handover[event->rat_handover], event->is_drop);
    ++*ta_selected_count(&rat_group->outcomes, event->is_drop);

    if (event->has_signal != 0U) {
        ++*ta_selected_count(&summary->by_rsrp_band[rsrp_band], event->is_drop);
        ++*ta_selected_count(&summary->by_rsrq_band[rsrq_band], event->is_drop);
        ++*rsrp_count;
        ++*rsrq_count;
        *rsrp_sum += (int64_t)event->rsrp_dbm;
        *rsrq_sum += (int64_t)event->rsrq_db;
    }

    return TA_STATUS_OK;
}

ta_status ta_analyzer_add_event(ta_analyzer *analyzer, const ta_event *event)
{
    return ta_add_one_event(analyzer, event);
}

ta_status ta_analyzer_add_events(
    ta_analyzer *analyzer,
    const ta_event *events,
    size_t event_count,
    size_t *out_processed_count)
{
    size_t index;

    if (analyzer == NULL || out_processed_count == NULL ||
        (events == NULL && event_count > 0U)) {
        return TA_STATUS_INVALID_ARGUMENT;
    }

    *out_processed_count = 0U;
    for (index = 0U; index < event_count; ++index) {
        ta_status status = ta_add_one_event(analyzer, &events[index]);
        if (status != TA_STATUS_OK) return status;
        ++(*out_processed_count);
    }

    return TA_STATUS_OK;
}

ta_status ta_analyzer_get_summary(const ta_analyzer *analyzer, ta_summary *out_summary)
{
    if (analyzer == NULL || out_summary == NULL) return TA_STATUS_INVALID_ARGUMENT;
    *out_summary = analyzer->summary;
    return TA_STATUS_OK;
}

const char *ta_status_message(ta_status status)
{
    switch (status) {
    case TA_STATUS_OK:
        return "success";
    case TA_STATUS_INVALID_ARGUMENT:
        return "invalid argument";
    case TA_STATUS_INVALID_EVENT:
        return "invalid event values";
    case TA_STATUS_TOO_MANY_RAT_CODES:
        return "too many distinct disconnect RAT codes";
    case TA_STATUS_COUNTER_OVERFLOW:
        return "summary counter overflow";
    case TA_STATUS_ALLOCATION_FAILED:
        return "memory allocation failed";
    default:
        return "unknown status";
    }
}
