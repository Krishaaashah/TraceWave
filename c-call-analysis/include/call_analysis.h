#ifndef CALL_ANALYSIS_H
#define CALL_ANALYSIS_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define TA_RSRP_BAND_COUNT 6U
#define TA_RSRQ_BAND_COUNT 5U
#define TA_MAX_DISCONNECT_RAT_GROUPS 16U

typedef struct ta_analyzer ta_analyzer;

typedef enum ta_status {
    TA_STATUS_OK = 0,
    TA_STATUS_INVALID_ARGUMENT,
    TA_STATUS_INVALID_EVENT,
    TA_STATUS_TOO_MANY_RAT_CODES,
    TA_STATUS_COUNTER_OVERFLOW,
    TA_STATUS_ALLOCATION_FAILED
} ta_status;

/* Values count rows in the records provided to the analyzer. */
typedef struct ta_outcome_counts {
    uint64_t drop_labeled;
    uint64_t non_drop;
} ta_outcome_counts;

typedef struct ta_rat_group {
    int16_t disconnect_rat;
    ta_outcome_counts outcomes;
} ta_rat_group;

/*
 * One normalized call-disconnection record.
 *
 * is_drop, rat_handover, and has_signal must be 0 or 1.
 * disconnect_rat must be non-negative.
 * If has_signal is 1, RSRP must be in [-200, 0] dBm and RSRQ in [-100, 0] dB.
 * Signal values are integer dB values, matching the current CaDENCE schema.
 */
typedef struct ta_event {
    int16_t disconnect_rat;
    uint8_t is_drop;
    uint8_t rat_handover;
    uint8_t has_signal;
    int16_t rsrp_dbm;
    int16_t rsrq_db;
} ta_event;

typedef struct ta_summary {
    uint64_t total_events;
    uint64_t drop_labeled_events;
    uint64_t non_drop_events;

    /* Index 0 is false; index 1 is true. */
    ta_outcome_counts by_handover[2];

    /*
     * RSRP bands, in order:
     * < -115, [-115,-105), [-105,-95), [-95,-85), [-85,-75), >= -75 dBm.
     */
    ta_outcome_counts by_rsrp_band[TA_RSRP_BAND_COUNT];

    /*
     * RSRQ bands, in order:
     * < -16, [-16,-13), [-13,-10), [-10,-7), >= -7 dB.
     */
    ta_outcome_counts by_rsrq_band[TA_RSRQ_BAND_COUNT];

    size_t disconnect_rat_group_count;
    ta_rat_group disconnect_rat_groups[TA_MAX_DISCONNECT_RAT_GROUPS];

    /* Divide each sum by its matching count to compute a mean. */
    int64_t rsrp_sum_drop_dbm;
    uint64_t rsrp_count_drop;
    int64_t rsrq_sum_drop_db;
    uint64_t rsrq_count_drop;
    int64_t rsrp_sum_non_drop_dbm;
    uint64_t rsrp_count_non_drop;
    int64_t rsrq_sum_non_drop_db;
    uint64_t rsrq_count_non_drop;
} ta_summary;

/* Creates a zeroed analyzer. Returns NULL if allocation fails. */
ta_analyzer *ta_analyzer_create(void);

/* Destroys an analyzer. Passing NULL is allowed. */
void ta_analyzer_destroy(ta_analyzer *analyzer);

/* Clears all accumulated data. */
ta_status ta_analyzer_reset(ta_analyzer *analyzer);

/* Adds one record. Invalid input leaves the analyzer unchanged. */
ta_status ta_analyzer_add_event(ta_analyzer *analyzer, const ta_event *event);

/*
 * Adds a batch of records. Each event is applied atomically; if one event is
 * invalid, earlier events in the batch remain accumulated and
 * out_processed_count reports how many succeeded. A zero-length batch is OK.
 */
ta_status ta_analyzer_add_events(
    ta_analyzer *analyzer,
    const ta_event *events,
    size_t event_count,
    size_t *out_processed_count);

/* Copies the current summary into caller-owned storage. */
ta_status ta_analyzer_get_summary(const ta_analyzer *analyzer, ta_summary *out_summary);

/* Returns a stable, human-readable message for a status value. */
const char *ta_status_message(ta_status status);

#ifdef __cplusplus
}
#endif

#endif
