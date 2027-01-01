#include <math.h>
#include "voice.h"

int zero_voice_arm(zero_voice *voice, int64_t group_start_us, int64_t offset_us,
                   uint32_t duration_us, double hz)
{
    if (!voice || group_start_us < 0 || offset_us > group_start_us ||
        offset_us < group_start_us - INT64_MAX || !duration_us ||
        !isfinite(hz) || hz < 80 || hz > 1200) return -1;
    voice->start_us = group_start_us - offset_us;
    voice->duration_us = duration_us;
    voice->hz = hz;
    return 0;
}

int zero_voice_render(const zero_voice *voice, int64_t local_us, uint32_t rate,
                      int16_t *samples, uint32_t frames)
{
    if (!voice || !samples || !voice->duration_us || local_us < 0 ||
        rate < 8000 || rate > 96000) return -1;
    /* Absolute phase lets a late participant join mid-call without replay. */
    double start = (double)(local_us - voice->start_us);
    for (uint32_t i = 0; i < frames; i++) {
        double us = start + i * (1000000.0 / rate);
        samples[i] = 0;
        if (us < 0 || us >= voice->duration_us) continue;
        double u = us / voice->duration_us;
        double phase = 6.283185307179586 * voice->hz * us * 1e-6 * (1.10 - .12*u);
        double envelope = fmin(1, fmin(us / 8000, (voice->duration_us-us) / 30000));
        samples[i] = (int16_t)(envelope * (12000*sin(phase) + 4500*sin(2*phase) + 2500*sin(3*phase)));
    }
    return 0;
}
