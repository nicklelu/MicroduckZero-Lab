/* Sagittal feedback for unassisted supine recovery. Time is in microseconds.
 * Five-column tables use hip, knee, ankle, neck, head order. Adaptations
 * depend on sensed gravity and motion time, never the test's initial angle. */
static const double tuck_gain[5] = {-10.121479, 1.715128, 1.746174, -3.768732, -0.718726};
static const double roll_gain[5] = {0.018433, -0.307826, 1.069043, -1.217286, -1.625755};

static void compensate(pose *p, const double *k, double e)
{
    p->hip   += bound(e*k[0], .35);
    p->knee  += bound(e*k[1], .35);
    p->ankle += bound(e*k[2], .35);
    p->neck  += bound(e*k[3], .35);
    p->head  += bound(e*k[4], .35);
}

/* The vertical gravity component remains sensitive to pitch near supine. */
static void guide_roll(pose *p, const zero_input *in, uint64_t t)
{
    if (t >= 420000 && t < 540000) {
        static const double ref[] = {.038,.029,.028,.053,.094,.132,.041};
        int i = (int)((t-420000)/20000);
        double u = (t % 20000)/20000.;
        double e = in->gravity[2] - (ref[i] + u*(ref[i+1]-ref[i]));
        compensate(p, tuck_gain, fmax(0.,e-.012));
    }
    if (t >= 600000 && t < 700000) {
        static const double ref[] = {-.322,-.426,-.556,-.704,-.847,-.937};
        int i = (int)((t-600000)/20000);
        double u = (t % 20000)/20000.;
        double e = in->gravity[2] - (ref[i] + u*(ref[i+1]-ref[i]));
        compensate(p, roll_gain, fmin(0., e+.007));
    }
}

/* Joint targets at 60 ms intervals during extension. */
static const double extend_gain[40] = {
    0.722657, 1.5570667, -1.4492318, -0.6558193, -1.2269686,
    0.390066, 1.5558265, -0.6653213, 0.1919809, -0.046227,
    -0.8038644, -0.4155068, 0.4115424, -0.3819458, 1.009104,
    0.5094331, 0.8141809, 0.9598833, 1.04, 0.0879461,
    -0.8255812, -0.1590406, 0.2649059, 0.4063584, 0.5339759,
    -0.4073612, 0.05722, 0.4399274, 0.3665665, 0.3447919,
    -0.4630892, -0.0953916, 0.4698001, 0.3610619, 0.3335345,
    -0.4462451, -0.0776045, 0.4578648, 0.3595597, 0.3325933,
};

/* Hip, knee and ankle offsets at 50 Hz to damp knee rebound. */
static const double trim_gain[48] = {
    0.0, 0.0371854, -0.0057362,
    -0.0414048, 0.0, 0.0,
    0.0345131, 0.0, 0.0,
    0.1277847, 0.0, 0.0,
    0.0, 0.0, 0.0216701,
    0.0, -0.1976611, -0.0081523,
    0.28, -0.0629543, -0.052381,
    -0.0043616, 0.0, 0.0,
    0.0, 0.0, 0.0,
    0.2345138, 0.1317654, 0.0936407,
    0.1676107, 0.069154, 0.1739885,
    -0.1533394, 0.061153, -0.0881588,
    0.0784665, -0.0507393, -0.1010021,
    0.0711613, -0.0437499, -0.1368095,
    -0.019797, -0.0330409, -0.0762533,
    0.0951139, 0.0412035, 0.025415,
};

static void trim_extension(pose *p, uint64_t t)
{
    if (t < 760000 || t >= 1080000) return;
    int i = (int)((t-760000)/20000);
    const double *v = trim_gain+3*i;
    p->hip += v[0];
    p->knee += v[1];
    p->ankle += v[2];
}

/* Track the gravity projection of the nominal landing, using the IMU only. */
static const double track_gain[20] = {
    -0.2731466, -0.0083618, 1.0229988, -0.9203061, -0.0023603,
    2.6863125, -0.0013828, -0.215229, 2.401835, -0.0130958,
    -0.145973, -1.4342534, -1.0555827, -0.4853031, -0.1702816,
    1.0023272, -0.1184312, 0.4109391, -0.3878864, -0.0576973,
};
static void track_extension(pose *p, const zero_input *in, uint64_t t)
{
    if (t < 700000 || t >= 1100000) return;
    static const double ref[] = {
        -.386845,-.255748,-.1422884,-.0422984,.0335762,
        .0741827,.0737643,.0365777,.0161452,.0173826,
        -.0418162,-.0759311,-.064091,-.0271037,-.0021728,
        .0064665,.0082679,.0008457,-.0051213,-.0066412,-.0048408
    };
    int i = (int)((t-700000)/20000);
    double u = (t % 20000)/20000.;
    double e = in->gravity[0] - (ref[i] + u*(ref[i+1]-ref[i]));
    compensate(p,track_gain+(i/5)*5,e);
}

/* Six 40 ms intervals during the transition to stance. First three
 * columns scale 0.05 rad offsets, then feedback gains on the same joints. */
static const double settle_gain[36] = {
    0.108395, -0.0316616, 0.5466178, 0.4203175, -0.1280864, 0.1110916,
    0.421703, -0.3980924, -0.0511588, 0.1665711, -0.5289537, -0.1585825,
    -1.1397383, 0.4821588, -0.0866744, -0.0449146, 0.1760845, -0.6351436,
    -0.7724586, 0.2890746, -0.0151302, 0.5820304, 0.5788024, -0.6999814,
    0.0740624, -0.6703143, 0.1629593, 0.060944, 0.6103998, -0.0928091,
    0.0438439, -0.7573071, 0.2805809, -0.2428379, 0.1835682, -0.1214976,
};

static void settle_extension(pose *p, const zero_input *in, uint64_t t)
{
    if (t < 980000 || t >= 1220000) return;
    int i = (int)((t-980000)/40000);
    double e = bound(in->gravity[0], .12);
    const double *k = settle_gain + 6*i;
    p->hip += bound(k[0]*.05 + k[3]*e,.15);
    p->knee += bound(k[1]*.05 + k[4]*e,.15);
    p->ankle += bound(k[2]*.05 + k[5]*e,.15);
}

/* Limit the last forward swing without disturbing a centered body. */
static const double sway_gain[10] = {
    -0.0565293, 0.0251733, 0.0520456, -0.1499313, 0.0808553,
    -0.0151056, -0.1347363, -0.1547914, 0.9304926, -0.1920261,
};
static void damp_forward(pose *p, const zero_input *in, uint64_t t)
{
    if (t < 1120000 || t >= 1320000) return;
    double excess = fmax(0., in->gravity[0]-.065);
    compensate(p, sway_gain + (t < 1220000 ? 0 : 5), excess);
}

static pose extension_pose(int i, pose home)
{
    if (i >= 8) return home;
    const double *v = extend_gain+5*i;
    pose p = {v[0],v[1],v[2],v[3],v[4],i < 2 ? .25 : 1.};
    return p;
}

static void correct_landing(pose *p, const zero_input *in, uint64_t t, int *done, pose home)
{
    uint32_t windup = (uint32_t)(back_up[0].duration * 1000000 + .5);
    if (t < windup) return;
    t = t - windup + 200000;
    /* Remain in recovery through the final balance correction even if
     * the measured settling time is earlier than the end of the action. */
    if (t >= 680000 && t < 1320000) {
        int i = (int)((t-680000) / 60000);
        double u = ((t-680000) % 60000) / 60000.;
        *p = blend(extension_pose(i,home), extension_pose(i+1,home), u);
        *done = 0;
    }
    guide_roll(p, in, t);
    trim_extension(p,t);
    track_extension(p,in,t);
    settle_extension(p,in,t);
    damp_forward(p,in,t);
}
