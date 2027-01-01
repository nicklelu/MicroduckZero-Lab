#ifndef MICRODUCK_VOICE_H
#define MICRODUCK_VOICE_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

/* One mono voice per participant. All timestamps are in microseconds.
 * The platform estimates group_time - local_time and supplies the timestamp
 * of the first sample that will actually reach the DAC, not packet receipt. */
typedef struct {
    int64_t start_us;
    uint32_t duration_us;
    double hz;
} zero_voice;

int zero_voice_arm(zero_voice *voice, int64_t group_start_us, int64_t offset_us,
                   uint32_t duration_us, double hz);
int zero_voice_render(const zero_voice *voice, int64_t local_us, uint32_t rate,
                      int16_t *samples, uint32_t frames);
#ifdef __cplusplus
}
#endif
#endif
