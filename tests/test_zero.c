/* Portable controller API checks. Requires only the C99 library. */
#include "zero.h"
#include <assert.h>
#include <math.h>

int main(void)
{
    const double home[ZERO_JOINTS] = {0};
    zero_input sample = {0};
    zero_output out, other;
    zero_state a, b;
    sample.gravity[2] = -1;
    assert(zero_reset(&a, ZERO_STAND, home) == 0);
    assert(zero_step(&a, &sample, 20000, &out) == 0);
    sample.gyro[1] = 0.5;
    assert(zero_step(&a, &sample, 20000, &other) == 0);
    assert(fabs(other.target[ZERO_L_ANKLE] - out.target[ZERO_L_ANKLE] - .1) < 1e-12);
    assert(fabs(other.target[ZERO_R_ANKLE] - out.target[ZERO_R_ANKLE] + .1) < 1e-12);

    assert(zero_reset(&a, ZERO_WALK, home) == 0);
    sample.gyro[1] = 0;
    for (int i = 0; i < 80; ++i)
        assert(zero_step(&a, &sample, 20000, &out) == 0);
    b = a;
    sample.q[ZERO_L_ROLL] = NAN;
    double saved = out.target[ZERO_L_ROLL];
    assert(zero_step(&a, &sample, 20000, &out) == -1);
    assert(out.target[ZERO_L_ROLL] == saved);
    sample.q[ZERO_L_ROLL] = 0;
    assert(zero_step(&a, &sample, 0, &out) == -1);
    assert(a.elapsed_us == b.elapsed_us);
    /* Both samples arrive at t=1.6 s after the same history. Changing the
     * length of the next interval must not change this sample's command. */
    sample.yaw_rad = .4;
    assert(zero_step(&a, &sample, 10000, &out) == 0);
    assert(zero_step(&b, &sample, 20000, &other) == 0);
    for (int j = 0; j < ZERO_JOINTS; ++j)
        assert(out.target[j] == other.target[j]);
    assert(a.elapsed_us + 10000 == b.elapsed_us);
    return 0;
}
