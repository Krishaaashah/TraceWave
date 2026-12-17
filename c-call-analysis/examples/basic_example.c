#include "call_analysis.h"

#include <inttypes.h>
#include <stdio.h>

static int add_sample(ta_analyzer *analyzer, ta_event event)
{
    ta_status status = ta_analyzer_add_event(analyzer, &event);
    if (status != TA_STATUS_OK) {
        fprintf(stderr, "Could not add event: %s\n", ta_status_message(status));
        return 0;
    }
    return 1;
}

int main(void)
{
    ta_analyzer *analyzer = ta_analyzer_create();
    ta_summary summary;
    size_t index;

    if (analyzer == NULL) {
        fprintf(stderr, "Could not create analyzer.\n");
        return 1;
    }

    /* Tiny demonstration only; these records are illustrative, not dataset rows. */
    if (!add_sample(analyzer, (ta_event){13, 1U, 1U, 1U, -118, -17}) ||
        !add_sample(analyzer, (ta_event){13, 0U, 0U, 1U, -91, -10}) ||
        !add_sample(analyzer, (ta_event){20, 1U, 1U, 1U, -104, -14})) {
        ta_analyzer_destroy(analyzer);
        return 1;
    }

    if (ta_analyzer_get_summary(analyzer, &summary) != TA_STATUS_OK) {
        fprintf(stderr, "Could not read analyzer summary.\n");
        ta_analyzer_destroy(analyzer);
        return 1;
    }

    printf("events:          %" PRIu64 "\n", summary.total_events);
    printf("drop-labeled:    %" PRIu64 "\n", summary.drop_labeled_events);
    printf("non-drop:        %" PRIu64 "\n", summary.non_drop_events);
    printf("handover=true:   drop=%" PRIu64 ", non-drop=%" PRIu64 "\n",
           summary.by_handover[1].drop_labeled, summary.by_handover[1].non_drop);
    printf("mean RSRP drop:  %.2f dBm\n",
           summary.rsrp_count_drop == 0U ? 0.0 :
           (double)summary.rsrp_sum_drop_dbm / (double)summary.rsrp_count_drop);

    for (index = 0U; index < summary.disconnect_rat_group_count; ++index) {
        const ta_rat_group *group = &summary.disconnect_rat_groups[index];
        printf("disconnect RAT %d: drop=%" PRIu64 ", non-drop=%" PRIu64 "\n",
               (int)group->disconnect_rat,
               group->outcomes.drop_labeled,
               group->outcomes.non_drop);
    }

    ta_analyzer_destroy(analyzer);
    return 0;
}
