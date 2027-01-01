#include "duckvoice.h"
#include <math.h>
#include <string.h>

#define PI 3.14159265359f
#define MS (DUCKVOICE_RATE/1000)
#define COUNT(a) (sizeof(a) / sizeof((a)[0]))

/* Articulation targets. t is percent of voiced word duration, F1..3 in Hz.
 * Upper formants are attenuated at lip closure. All moods use the same tract. */
typedef struct {
    float t, f1, f2, f3, loudness, upper;
} mouth;
static const mouth one[] = { /* w, stressed STRUT vowel, alveolar n */
    {  0, 310,  670, 2310, 0,   .34f},
    {  9, 335,  705, 2330, .62f,.36f},
    { 21, 435,  860, 2450, .83f,.68f},
    { 37, 675, 1250, 2600, 1,   1},
    { 55, 644, 1320, 2620, .94f,1},
    { 69, 470, 1650, 2660, .77f,.75f},
    { 76, 315, 1700, 2700, .73f,.20f},
    { 91, 298, 1660, 2650, .56f,.20f},
    {100, 280, 1600, 2600, 0,   .18f}
};
static const mouth more[] = { /* m, rounded open vowel, lowered F3 for r */
    {  0, 255,  950, 2180, 0,   .15f},
    {  6, 265,  950, 2180, .45f,.16f},
    { 14, 275,  900, 2220, .59f,.20f},
    { 28, 492,  801, 2410, .91f,.85f},
    { 42, 547,  895, 2410, 1,   1},
    { 58, 503,  942, 2150, .92f,.96f},
    { 74, 456, 1150, 1630, .76f,.90f},
    { 87, 403, 1240, 1545, .51f,.87f},
    {100, 405, 1340, 1600, 0,   .74f}
};
static const mouth time_vowel[] = { /* aI, closing into m */
    {  0, 500, 1730, 2710, 0,   .96f},
    { 12, 785, 1510, 2680, .92f,   1},
    { 27, 804, 1360, 2600, 1,   1},
    { 39, 714, 1490, 2680, .93f,1},
    { 52, 527, 1890, 2750, .82f,.99f},
    { 64, 402, 2180, 2810, .71f,.92f},
    { 72, 369, 1940, 2680, .66f,.67f},
    { 80, 282, 1160, 2260, .56f,.20f},
    { 91, 254,  960, 2170, .44f,.15f},
    {100, 250,  950, 2130, 0,   .14f}
};
static const mouth chirp[] = {
    {0,360,690,1830,0,.64f}, {13,450,910,2110,.62f,.68f}, {27,790,1490,2510,.9f,1},
    {49,760,1600,2630,.82f,1}, {74,555,1420,2240,.44f,.73f}, {100,305,960,2070,0,.31f}
};
typedef struct {
    const mouth *path;
    unsigned count;
} word;
static const word words[] = {
    {one, COUNT(one)}, {more, COUNT(more)}, {time_vowel, COUNT(time_vowel)},
    {chirp, COUNT(chirp)}, {chirp, COUNT(chirp)}
};

/* Gap before each word (including the closure before /t/), vowel timing,
 * relative stress, then pitch at 0, 25, 50, 75, 100 percent. */
typedef struct {
    uint16_t gap, duration;
    float stress, hz[5];
} inflection;
static const inflection score[DUCKVOICE_MOODS][COUNT(words)] = {
    [DUCKVOICE_EXCITED] = {{48,179,.89f,{210,340,387,295,253}}, {0,205,.98f,{252,305,273,249,241}},
     {64,338,1.05f,{303,454,386,251,174}}, {52,141,.65f,{232,454,371,253,119}},
     {25,107,.57f,{296,383,325,201,163}}},
    [DUCKVOICE_CURIOUS] = {{59,216,.76f,{234,245,302,268,214}}, {0,263,.93f,{215,252,298,214,156}},
     {230,487,.90f,{206,174,260,424,482}}},
    [DUCKVOICE_SAD] = {{188,248,.73f,{182,370,303,216,197}}, {0,558,.81f,{197,356,302,254,192}},
     {165,489,.69f,{227,327,258,177,126}}},
    [DUCKVOICE_SLEEPY] = {{269,307,.72f,{151,238,232,169,138}}, {69,529,.67f,{152,203,266,180,135}},
     {318,551,.73f,{202,222,173,143,117}}, {0,228,.6f,{114,105,103,98,92}}}
};

static float mix(float a, float b, float t) { return a + (b-a)*t; }
static float ease(float x) { return x*x*(3.f-2.f*x); }

static mouth articulate(word w, float t)
{
    unsigned i=1;
    while (i+1 < w.count && w.path[i].t < t) ++i;
    mouth a=w.path[i-1], b=w.path[i];
    float t0=(t-a.t)/(b.t-a.t);
    float u=mix(t0,ease(t0),.44f);
    mouth m={t, mix(a.f1,b.f1,u), mix(a.f2,b.f2,u), mix(a.f3,b.f3,u),
             mix(a.loudness,b.loudness,u), mix(a.upper,b.upper,u)};
    return m;
}

/* A conjugate pole pair excited by each glottal closure. Re-tuning a pole
 * rotates its saved state, so a new target never resets the ringing. */
static void tune(duckvoice_pole *p, float hz, float width, float gain)
{
    float a=2.f*PI*hz/DUCKVOICE_RATE, r=expf(-PI*width/DUCKVOICE_RATE);
    p->c=r*cosf(a);
    p->s=r*sinf(a);
    p->gain=gain;
}

/* An unvoiced intake passes through the same tract as the words. */
static void breathe(duckvoice *v, float u, float strength, float height)
{
    float arc=sinf(PI*u);
    /* Breath is unpitched. Do not pulse-gate it with the inaudible glottis. */
    v->air=.42f*strength*arc*arc;
    tune(&v->pole[0],height*(380+170*arc),220,.78f);
    tune(&v->pole[1],height*(1090+240*u),315,-.48f);
    tune(&v->pole[2],height*2130,420,.34f);
    tune(&v->pole[3],height*3020,545,-.23f);
    tune(&v->pole[4],height*3800,610,.12f);
}

static void onset(duckvoice *v, unsigned i, unsigned ms, const inflection *k)
{
    if (i==0) {
        float u=(float)ms/k->gap;
        if (v->mood==DUCKVOICE_SAD) {
            float sniff=u<.57f ? u/.57f : (u-.57f)/.43f;
            breathe(v,sniff,u<.57f ? .44f : .32f,1.44f);
        } else if (v->mood==DUCKVOICE_SLEEPY) breathe(v,u,.31f,1.01f);
        else breathe(v,u,.048f,1.18f);
    }
    if (i==2 && ms+72<k->gap && v->mood!=DUCKVOICE_EXCITED) {
        float u=(float)ms/(k->gap-72);
        if (v->mood==DUCKVOICE_SAD) breathe(v,u,.11f,1.27f);
        if (v->mood==DUCKVOICE_SLEEPY) breathe(v,u,.08f,.98f);
    }
    if (i==2 && k->gap-ms<=52) {
        float b=(float)(52-(k->gap-ms));
        v->burst=k->stress*(.57f*expf(-b*.17f)+.047f*(1.f-b/52.f));
        v->air=.155f*k->stress*sinf(PI*b/65.f);
        tune(&v->pole[0],730,280,.45f);
        tune(&v->pole[1],1720,390,-.65f);
        tune(&v->pole[2],2800,480,.47f);
        tune(&v->pole[3],4400,800,-.48f);
        tune(&v->pole[4],5600,950,.28f);
    }
}

static void phonate(duckvoice *v, mouth m, float pitch, float level,
                    float air, float u, int chirp_voice)
{
    /* Most of the bill colour lives on open vowels. Keep the nasals soft. */
    float d=v->accent, duck=d*m.upper;
    float scoop=u<.36f ? sinf(PI*u/.36f) : 0.f;
    float seconds=v->position/(float)DUCKVOICE_RATE;
    float drift=.016f*sinf(2*PI*5.4f*seconds+1.1f*sinf(9*seconds))+
                .009f*sinf(2*PI*9.6f*seconds+.82f*sinf(14*seconds));
    pitch*=1+drift+.055f*duck*scoop;
    float size=1.05f+.194f*d+.054f*(m.loudness-.5f);
    if (v->mood==DUCKVOICE_SLEEPY) size*=.991f-.045f*sinf(PI*u);
    if (v->mood==DUCKVOICE_SAD) size*=1.015f;
    v->pitch=pitch*(1.f+.162f*d);
    v->voice=level;
    v->air=air*level;
    v->closure=.00049f-.000105f*duck-.000035f*scoop;
    if (v->mood==DUCKVOICE_SLEEPY) v->closure+=.00006f;
    if (chirp_voice) v->closure=.00021f;
    float upper=m.upper;
    v->parallel=1-.70f*upper;
    float grow=1+.037f*(pitch/255.f-1.f);
    size*=grow;
    v->resonance=(1-v->parallel)*(1.f-.73f*m.f1/m.f2)*(1.f-.38f*m.f2/m.f3);
    v->reed=duck*(.19f+.20f*scoop+.30f*(chirp_voice));
    if (v->mood==DUCKVOICE_SLEEPY) v->reed*=.56f;
    float chirrup=sinf(2*PI*(23*seconds+.12f*sinf(PI*8.3f*seconds)));
    v->pitch*=1+v->reed*(chirp_voice ? .118f : .054f)*chirrup;
    tune(&v->pole[0],size*m.f1,108+52*duck,1);
    tune(&v->pole[1],size*m.f2,131+45*duck,-upper*(.61f+.12f*duck));
    tune(&v->pole[2],size*m.f3,176+50*duck,upper*(.25f+.07f*duck));
    tune(&v->pole[3],size*3380,286,-upper*.15f);
    tune(&v->pole[4],1490+328*scoop+110*duck,262,-duck*(.47f+.16f*chirrup));
    /* Normalize each stage of the serial tract at DC. Reuse the parallel
     * poles' centre frequencies, but not their gains or histories. */
    for (unsigned k=0;k<3;k++) {
        duckvoice_pole *p=&v->pole[k+5];
        p->c=v->pole[k].c;
        p->s=v->pole[k].s;
        p->gain=((1-p->c)*(1-p->c)+p->s*p->s)/p->s;
    }
}

static void voice_word(duckvoice *v, unsigned i, unsigned ms, const inflection *k)
{
    float u=(float)ms/k->duration;
    if (v->mood==DUCKVOICE_SLEEPY && i==3) {
        breathe(v,u,.30f,1.03f-.19f*u);
        return;
    }
    /* Lengthening a word mostly lengthens its stressed vowel. */
    float articulation=u;
    if (i==1 || i==2) {
        float hold=(k->duration-240.f)*.000315f;
        articulation+=hold*sinf(2*PI*u)*u*(1-u)*3.f;
    }
    mouth m=articulate(words[i],100.f*articulation);
    int j=(int)(4*u);
    float fraction=4*u-j;
    float pitch=mix(k->hz[j],k->hz[j+1],mix(fraction,ease(fraction),.45f));
    /* Nasal liaison between "one" and "more" when spoken together. */
    if (i==0 && u>.86f && v->mood!=DUCKVOICE_SLEEPY)
        m.loudness=mix(m.loudness,.52f,ease((u-.86f)/.14f));
    if (i==1 && u<.092f && v->mood!=DUCKVOICE_SLEEPY)
        m.loudness=mix(.52f,m.loudness,ease(u/.092f));
    float level=k->stress*m.loudness;
    float air=.148f;
    if (v->mood==DUCKVOICE_EXCITED) {
        if (i==0 || i==2) pitch*=1+.056f*sinf(PI*2*u);
        if (i>=3) air=.21f;
    } else if (v->mood==DUCKVOICE_CURIOUS && i==2) {
        /* Carry the question up through the closing m. */
        level*=.89f+.36f*u;
        if (u>.65f) {
            float hold=(u-.65f)/.35f;
            level+=.25f*sinf(PI*hold);
            m.f1+=135.f*hold;
        }
    }
    if (v->mood==DUCKVOICE_SAD) {
        float trem=sinf(2*PI*(5.4f*u+.51f*u*u)*k->duration/1000.f);
        pitch*=1+(.034f+.051f*u)*trem;
        level*=.93f+.15f*trem;
        air=.115f;
        if (i==1) {
            float sob=expf(-290.f*(u-.56f)*(u-.56f));
            level*=1-.84f*sob;
            pitch*=1+.28f*sob;
        }
    } else if (v->mood==DUCKVOICE_SLEEPY) {
        level*=1.f-(i==2 ? .44f : .12f)*u;
        air=.202f+.077f*u;
        if (i==1) {
            float yawn=sinf(PI*u);
            m.f1+=101.f*yawn*yawn;
            level*=.96f-.21f*yawn;
        }
        pitch*=1+.021f*sinf(PI*(4*u+.25f));
    }
    phonate(v,m,pitch,level,air,u,i>=3);
    if (i==2 && ms<30) v->air+=.15f*k->stress*(1-ms/30.f);
    if (i==1 && u>.77f) v->air+=.086f*sinf(PI*(u-.77f)/.23f);
    if (v->mood==DUCKVOICE_SLEEPY && i==2 && u>.65f) {
        float fade=(u-.65f)/.35f;
        v->air+=.134f*sinf(PI*fade);
        v->voice*=1.f-.55f*fade;
    }
}

static void reset_source(duckvoice *v)
{
    v->voice=v->air=v->burst=0.f;
    v->parallel=1;
    v->resonance=0;
    v->reed=0;
    v->closure=.00028f;
}

static void control(duckvoice *v, unsigned ms)
{
    unsigned i;
    const inflection *k=score[v->mood];
    reset_source(v);
    for (i=0;i<COUNT(words);i++,k++) {
        /* Breath, closure, then release before the next vowel. */
        if (ms < k->gap) {
            onset(v,i,ms,k);
            return;
        }
        ms-=k->gap;
        if (ms<k->duration) break;
        ms-=k->duration;
    }
    if (i==COUNT(words)) return;
    voice_word(v,i,ms,k);
}

static float noise(duckvoice *v)
{
    v->noise=1664525u*v->noise+1013904223u;
    return (v->noise>>8)*(1.f/8388608.f)-1.f;
}

static int16_t sample(duckvoice *v, float jitter_scale)
{
    float n=noise(v);
    v->hz+=.009f*(v->pitch-v->hz);
    float step=v->hz*(1.f+v->jitter)/DUCKVOICE_RATE;
    v->phase+=step;
    if (v->phase>=1) {
        v->phase-=1;
        v->jitter=.66f*v->jitter+(.024f+.10f*v->reed)*jitter_scale*noise(v);
        v->shimmer=.67f*v->shimmer+.082f*noise(v);
    }
    /* Asymmetric glottal flow: open slowly, release in a short rounded
     * pulse. Differentiate before the tract, including the silent phase. */
    float opening=.48f+.29f*v->shimmer+.18f*v->jitter;
    /* A slightly different closure time on each pulse softens the
     * harmonic comb. Keep a closed phase at the highest question pitch. */
    float closing=fminf(.95f-opening,v->closure*v->hz*(1+.81f*v->shimmer));
    float u=v->phase<opening ? v->phase/opening :
        1.f-(v->phase-opening)/closing;
    float flow=u>0 ? ease(u) : 0.f;
    v->level+=.015f*(v->voice-v->level);
    float voiced=(v->flow-flow)*(1.f+v->shimmer)*v->level;
    v->flow=flow;
    float aspiration=v->air+v->reed*.24f*v->level;
    float source=voiced + aspiration*n*(.28f+v->level*(.34f*flow-.08f));
    /* Drive the first five resonators in parallel, then a separate cascade
     * of three from the same source. Blend according to bill opening. */
    float y=0, stage=source;
    for (unsigned i=0;i<COUNT(v->pole);i++) {
        duckvoice_pole *p=&v->pole[i];
        float x=p->c*p->x-p->s*p->y+p->gain*stage;
        p->y=p->s*p->x+p->c*p->y;
        p->x=x;
        if (i<5) y+=p->y*(i<3 ? v->parallel : 1.f);
        else stage=p->y;
    }
    y+=stage*6.2f*v->resonance;
    /* Round off the noise burst instead of a hard digital click. */
    v->hiss+=.65f*(n-v->hiss);
    y+=.29f*v->burst*(v->hiss-v->previous);
    v->previous=v->hiss;
    /* Soft nasal voicing as the beak closes. */
    y+=(.34f+.42f*v->parallel)*(v->flow-.5f*(opening+closing))*v->level;
    /* Soften sustained voicing, retaining the fricative transients. */
    v->warmth+=.39f*(y-v->warmth);
    y=mix(y,v->warmth,.76f*v->level);
    /* Short diffuse reflections with two different path lengths. */
    unsigned a=v->position%COUNT(v->early), b=v->position%COUNT(v->late);
    float x=v->early[a], z=v->late[b];
    v->early[a]=y+.28f*(x+z);
    v->late[b]=y+.28f*(x-z);
    y+=.15f*x+.11f*z;
    if (v->length-v->position<=20*MS)
        y*=ease((float)(v->length-v->position-1)/(20*MS));
    y*=.62f;
    return (int16_t)(30800.f*y/sqrtf(1.f+y*y));
}

int duckvoice_start(duckvoice *v, duckvoice_mood mood, float accent)
{
    if (!v || (unsigned)mood>=DUCKVOICE_MOODS || !(accent>=0 && accent<=1)) return -1;
    memset(v,0,sizeof *v);
    v->mood=mood;
    v->accent=accent;
    v->noise=64121;
    v->pitch=170;
    v->hz=v->pitch;
    v->length=104*MS;
    for (unsigned i=0;i<COUNT(words);i++) {
        const inflection *k=&score[mood][i];
        v->length+=(k->gap+k->duration)*MS;
    }
    return 0;
}

uint32_t duckvoice_render(duckvoice *v, int16_t *out, uint32_t capacity)
{
    if (!v || !out || v->position>=v->length) return 0;
    uint32_t n=v->length-v->position;
    if (capacity<n) n=capacity;
    for (uint32_t i=0;i<n;i++,v->position++) {
        if (!(v->position%MS)) control(v,v->position/MS);
        out[i]=sample(v,1.f);
    }
    return n;
}

#include "english.h"

/* The planner works in milliseconds. A space is a word boundary even
 * when two voiced sounds are joined without an audible pause. */
enum { START=1, LAST=2, STRESS=4, WEAK=8, QUESTION=16, EMPHASIS=32 };
static int event(duckvoice_text *s, char code, unsigned ms, unsigned flags)
{
    if (s->count>=COUNT(s->events)) return -1;
    s->events[s->count++]=(duckvoice_event){(uint16_t)ms,code,(uint8_t)flags};
    s->voice.length+=ms*MS;
    return 0;
}

static int plan_word(duckvoice_text *s, const char *phones, int weak, unsigned ending)
{
    static const float tempo[]={.82f,1.f,1.19f,1.46f};
    duckvoice_mood mood=s->voice.mood;
    int stress=strchr(phones,'\'')==NULL;
    unsigned flags=START|ending|(weak ? WEAK : 0);
    for (;*phones;phones++) {
        char c=*phones;
        if (c=='\'') { stress=1; continue; }
        float ms;
        if (is_vowel(c)) {
            ms=in_set(c,"YWeoBRiuO") ? 142 : 112;
            if (stress) { flags|=STRESS; stress=0; }
            else ms*=.72f;
            if (ending && (flags&STRESS)) ms*=mood==DUCKVOICE_CURIOUS ? 1.74f : 1.37f;
            if (mood==DUCKVOICE_SAD && (flags&STRESS)) ms*=1.24f;
            if (in_set(phones[1],"sfptkSTC")) ms*=.84f;
        } else if (in_set(c,"ptkC")) ms=82;
        else if (in_set(c,"bdgj")) ms=62;
        else if (in_set(c,"sSfTzZvD")) ms=86;
        else ms=in_set(c,"mNnlr") ? 69 : 56;
        float scale=tempo[mood];
        if (!is_vowel(c)) scale=mix(1,scale,.44f);
        if (weak) scale*=.77f;
        if (event(s,c,(unsigned)(ms*scale+.5f),flags)) return -1;
        flags&=~(START|STRESS);
    }
    return 0;
}

static int normalize(const char *text, char *buf)
{
    int words=0;
    for (unsigned i=0;;i++) {
        char c=text[i];
        if (!c) { buf[i]=0; return words; }
        if (i>=DUCKVOICE_TEXT_MAX) return 0;
        if (c>='A' && c<='Z') c+='a'-'A';
        if (letter(c) || in_set(c,"0123456789")) words=1;
        else if (!in_set(c," \t\r\n.,!?:;'-\"()")) return 0;
        buf[i]=c;
    }
}

static const char *lookup(const char *word)
{
    for (unsigned i=0;i<COUNT(lexicon);i++)
        if (!strcmp(word,lexicon[i].word)) return lexicon[i].sounds;
    return NULL;
}

static int plan(duckvoice_text *s, char *buf)
{
    duckvoice_mood mood=s->voice.mood;
    const inflection *k=score[mood];
    if (event(s,'<',k->gap,0)) return -1;
    char *p=buf;
    unsigned gap=0;
    while (*p) {
        if (!letter(*p) && !in_set(*p,"0123456789")) { p++; continue; }
        char *start=p;
        char spoken[2*DUCKVOICE_TEXT_MAX+8];
        const char *phones;
        int weak=0;
        if (!letter(*p)) phones=digit_names[*p++-'0'];
        else {
            while (letter(*p) || (*p=='\'' && letter(p[1]))) p++;
            char end=*p;
            *p=0;
            phones=lookup(start);
            if (!phones) {
                spell(start,spoken);
                phones=spoken;
                s->guessed[start-buf]=1;
            }
            weak=!strcmp(start,"the") || !strcmp(start,"a") || !strcmp(start,"an") ||
                 !strcmp(start,"to") || !strcmp(start,"of") || !strcmp(start,"and") ||
                 !strcmp(start,"is") || !strcmp(start,"at") || !strcmp(start,"for");
            *p=end;
        }
        unsigned boundary=0, ending=0;
        while (*p && !letter(*p) && !in_set(*p,"0123456789")) {
            if (in_set(*p,".!?\n")) boundary=245;
            else if (in_set(*p,",;:") && !boundary) boundary=140;
            if (*p=='?') ending|=QUESTION;
            if (*p=='!') ending|=EMPHASIS;
            p++;
        }
        if (boundary || !*p) ending|=LAST;
        if (gap) {
            if (ending && mood==DUCKVOICE_CURIOUS && gap<105) gap=105;
            /* Let vowels flow through the boundary. The START flag
             * keeps the next word's rhythm independent of the gap. */
            char tail=s->events[s->count-1].phone;
            if (gap<35 && (is_vowel(tail) || in_set(tail,"mnlrN")) &&
                (is_vowel(*phones) || in_set(*phones,"mnlyrw"))) gap=0;
            if (gap && event(s,' ',gap,0)) return -1;
        }
        if (plan_word(s,phones,weak && !ending,ending)) return -1;
        static const unsigned spaces[]={8,13,28,62};
        gap=spaces[mood]+boundary;
    }
    if (mood==DUCKVOICE_EXCITED || mood==DUCKVOICE_SLEEPY) {
        for (unsigned i=3;i<COUNT(words);i++) {
            if (k[i].gap && event(s,' ',k[i].gap,0)) return -1;
            if (k[i].duration && event(s,(char)('0'+i),k[i].duration,0)) return -1;
        }
    }
    return event(s,' ',104,0);
}

int duckvoice_text_start(duckvoice_text *s, const char *text, duckvoice_mood mood, float accent)
{
    char buf[DUCKVOICE_TEXT_MAX+1];
    if (!s) return -1;
    memset(s,0,sizeof *s);
    if (!text || !normalize(text,buf) || duckvoice_start(&s->voice,mood,accent)) return -1;
    /* Preserve the hand-timed reference take for reproducible comparisons. */
    if (!strcmp(buf,"one more time!")) return 0;
    s->voice.length=0;
    if (!plan(s,buf)) return 0;
    s->voice.length=0;
    return -1;
}

typedef struct {
    uint16_t f1, f2, f3;
    uint8_t gain, upper;
    char glide;
} target;

/* Open vowels and sonorants. Stops and fricatives have separate sources. */
static const target tract[128]={
    ['a']={810,1710,2640,100,100,0}, ['A']={760,1110,2540,99,100,0},
    ['V']={670,1280,2520,98,100,0}, ['@']={495,1470,2490,78,87,0},
    ['E']={575,1860,2530,98,100,0}, ['I']={410,2050,2690,91,96,0},
    ['i']={310,2330,3010,93,100,0}, ['O']={555,870,2460,94,96,0},
    ['U']={440,1080,2340,91,93,0}, ['u']={323,848,2290,92,88,0},
    ['R']={477,1360,1660,90,92,0}, ['Y']={784,1370,2600,99,100,'I'},
    ['W']={782,1380,2560,98,100,'U'}, ['e']={540,1900,2650,96,100,'i'},
    ['o']={564,1000,2370,99,98,'u'}, ['B']={565,910,2450,98,100,'I'},
    ['r']={385,1210,1530,74,84,0}, ['l']={398,1130,2850,70,60,0},
    ['w']={307,680,2010,68,64,0}, ['y']={284,2320,2930,69,85,0},
    ['m']={257,970,2200,62,15,0}, ['n']={289,1630,2650,64,19,0},
    ['N']={275,2010,2460,58,18,0}
};

static mouth shape(char c)
{
    target t=tract[(unsigned)c];
    mouth m={0,t.f1,t.f2,t.f3,t.gain*.01f,t.upper*.01f};
    return m;
}

static mouth interpolate(mouth a, mouth b, float u)
{
    mouth m={0,mix(a.f1,b.f1,u),mix(a.f2,b.f2,u),mix(a.f3,b.f3,u),
             mix(a.loudness,b.loudness,u),mix(a.upper,b.upper,u)};
    return m;
}

static float unit(float x) { return x<0 ? 0 : x>1 ? 1 : x; }

/* Keep the turbulence spectrum independent of the duck's pitch. */
static void consonant(duckvoice *v, char c, char next, float ms, float duration, float gain)
{
    int voiced=in_set(c,"bdgjvzZD");
    int stop=in_set(c,"ptkbdgCj");
    float u=ms/duration;
    float burst=0;
    if (stop) {
        float release=in_set(c,"Cj") ? .32f : voiced ? .74f : .53f;
        if (u<release) {
            if (voiced) phonate(v,shape('m'),155,.23f*gain*sinf(PI*u/release),.03f,u,0);
            return;
        }
        burst=expf(-.19f*(u-release)*duration);
        u=(u-release)/(1-release);
    }
    int velar=in_set(c,"kg");
    int labial=in_set(c,"pb");
    int sharp=in_set(c,"sztd");
    int broad=in_set(c,"SCZj");
    float center=sharp ? 5900 : broad ? 3180 : velar ? 1780 : 1400;
    float amount=sharp ? .54f : broad ? .67f : .46f;
    if (stop && next==' ') gain*=.68f;
    float envelope=amount*(.68f*sinf(PI*u)+.71f*burst);
    if (c=='h' && tract[(unsigned)next].gain) {
        mouth m=shape(next);
        center=m.f2;
        tune(&v->pole[0],m.f1,235,.78f);
    } else tune(&v->pole[0],voiced ? 265 : 810,180,voiced ? .6f : .08f);
    if (stop && !broad && tract[(unsigned)next].gain) {
        mouth m=shape(next);
        center=mix(center,m.f2,.65f*ease(u));
        tune(&v->pole[0],m.f1,280,.31f);
    }
    /* The same broadband hiss on all releases masks the difference
     * between /p/, /t/ and /k/. For velars use a compact burst and
     * let the following vowel colour the remaining aspiration. */
    if (velar) envelope*=1.18f-.38f*u;
    v->voice=voiced ? .33f*gain*sinf(PI*u) : 0;
    v->air=gain*envelope*(c=='h' ? .58f : .49f);
    v->burst=gain*envelope*(c=='h' ? .03f : velar ? .16f : labial ? .41f : .88f);
    tune(&v->pole[1],center,velar ? 475 : 840,velar ? -1.15f : -.85f);
    tune(&v->pole[2],center*1.3f,velar ? 680 : 1120,velar ? .68f : .52f);
    tune(&v->pole[3],center*1.54f,1550,-.47f);
    tune(&v->pole[4],4100,1410,.12f);
}

static void speak(duckvoice_text *s, unsigned ms)
{
    duckvoice *v=&s->voice;
    duckvoice_event e=s->events[s->current];
    char c=e.phone;
    reset_source(v);
    if (c==' ') return;
    if (c=='<') { onset(v,0,ms,score[v->mood]); return; }
    if (c=='3' || c=='4') {
        unsigned i=c-'0';
        voice_word(v,i,ms,&score[v->mood][i]);
        return;
    }
    if (!ms && (e.flags&START)) {
        s->word_start=s->elapsed;
        s->word_ms=e.duration;
        s->ordinal++;
        for (unsigned j=s->current+1;j<s->count && !(s->events[j].flags&START) &&
            s->events[j].phone!=' ';j++)
            s->word_ms+=s->events[j].duration;
    }
    /* Intro and trailing silence guarantee both neighbours exist. */
    char prev=s->events[s->current-1].phone, next=s->events[s->current+1].phone;
    float u=(float)ms/e.duration, w=(float)(s->elapsed-s->word_start+ms)/s->word_ms;
    static const float intensity[]={1,.91f,.76f,.64f};
    float gain=intensity[v->mood]*((e.flags&WEAK) ? .77f : 1.f);
    if (!tract[(unsigned)c].gain) {
        consonant(v,c,next,ms,e.duration,gain);
        return;
    }
    mouth m=shape(c);
    char glide=tract[(unsigned)c].glide;
    if (glide) m=interpolate(m,shape(glide),ease(unit((u-.21f)/.68f)));
    /* Consonants steer the tongue before the noise starts. Keep
     * some motion even in held vowels, without moving the end points
     * of a diphthong or a nasal. */
    if (is_vowel(c)) {
        float open=sinf(PI*u);
        m.f1*=.94f+.11f*open;
        m.f2*=1+.032f*(.5f-u);
        m.loudness*=.89f+.16f*open;
        char neighbour=u<.5f ? prev : next;
        if (in_set(neighbour,"bpfvdtzskg")) {
            int velar=in_set(neighbour,"kg");
            float locus=in_set(neighbour,"bpfv") ? 820 : velar ? 1930 : 1680;
            float edge=ease(unit(1-fminf(ms,e.duration-ms)/46.f));
            m.f2=mix(m.f2,locus,.51f*edge);
            if (velar) m.f3=mix(m.f3,2160,.87f*edge);
            m.f1=mix(m.f1,325,.63f*edge);
        }
    }
    float left=unit(ms/38.f), right=unit((e.duration-ms)/38.f);
    if (tract[(unsigned)prev].gain) {
        char tail=tract[(unsigned)prev].glide;
        m=interpolate(m,shape(tail ? tail : prev),.5f*ease(1-left));
    } else gain*=ease(unit(ms/16.f));
    if (tract[(unsigned)next].gain) m=interpolate(m,shape(next),.5f*ease(1-right));
    else gain*=ease(unit((e.duration-ms)/24.f));
    if (e.flags&START) gain*=.82f+.18f*left;
    if (s->events[s->current+1].flags&START) gain*=.74f+.26f*right;

    float stress=e.flags&STRESS ? 1 : .78f;
    float arc=sinf(PI*w);
    float t=v->position/(float)DUCKVOICE_RATE;
    int last=e.flags&LAST;
    float pitch, air=.133f;
    float lilt=sinf(2.2f*s->ordinal);
    float beat=arc*(.85f+.37f*lilt);
    if (e.flags&WEAK) beat*=.25f;
    switch (v->mood) {
    case DUCKVOICE_EXCITED:
        pitch=238+83*beat+19*sinf(PI*1.7f*w)+(last ? 64*arc-62*w : 0);
        break;
    case DUCKVOICE_CURIOUS:
        pitch=last ? 189+243*ease(unit((w-.21f)/.65f)) : 216+61*beat-29*w;
        break;
    case DUCKVOICE_SAD:
        pitch=(206+74*beat-58*w)*(1+.052f*sinf(2*PI*5.8f*t));
        gain*=1-.17f*w+.13f*sinf(2*PI*5.8f*t);
        if (last && (e.flags&STRESS)) gain*=1-.65f*expf(-124*(u-.52f)*(u-.52f));
        air=.16f;
        break;
    default:
        pitch=164+36*beat-(last ? 51 : 22)*w;
        gain*=1-(last ? .56f : .18f)*w;
        air=.236f;
    }
    pitch+=18*lilt+9*sinf(PI*5.3f*t);
    if (e.flags&WEAK) pitch*=.87f;
    if (e.flags&QUESTION) pitch+=44*ease(w);
    if (e.flags&EMPHASIS) gain*=1.06f;
    phonate(v,m,pitch,m.loudness*gain*stress,air,w,0);
}

uint32_t duckvoice_text_render(duckvoice_text *s, int16_t *out, uint32_t capacity)
{
    if (!s || !out) return 0;
    duckvoice *v=&s->voice;
    if (!s->count) return duckvoice_render(v,out,capacity);
    uint32_t n=v->length-v->position;
    if (n>capacity) n=capacity;
    for (uint32_t i=0;i<n;i++,v->position++) {
        if (!(v->position%MS)) {
            unsigned ms=v->position/MS-s->elapsed;
            if (ms==s->events[s->current].duration) {
                s->elapsed+=ms;
                s->current++;
                ms=0;
            }
            speak(s,ms);
        }
        out[i]=sample(v,1.f);
    }
    return n;
}

#include "qua_scores.h"

const char *duckvoice_song_id(duckvoice_tune tune)
{
    return (unsigned)tune<DUCKVOICE_SONGS ? songs[tune].id : NULL;
}

/* Always round from the start of the song, never from the previous note. */
static uint32_t song_time(uint32_t ticks, unsigned bpm)
{
    return ((ticks*5000u+bpm/2)/bpm)*MS;
}

static int legato_tune(duckvoice_tune tune)
{
    return tune==DUCKVOICE_PONY || tune==DUCKVOICE_LET_IT_GO ||
           tune==DUCKVOICE_PONY_HOOK || tune==DUCKVOICE_LET_IT_GO_HOOK;
}

static void begin_note(duckvoice_song *s)
{
    const melody *m=&songs[s->tune];
    qua_note n=m->notes[s->index];
    unsigned beat=(s->ticks+m->bar-m->pickup)%m->bar;
    s->stress=beat==0 ? 1.f : beat==m->bar/2 ? .94f : .84f;
    if (m->section_b) {
        /* Carry the accent into each new phrase. Let quieter lines grow
         * into B and lift the three opening pickup notes of the march. */
        if (s->index<m->section_b && m->gap<.08f) s->stress*=.87f;
        if (s->tune==DUCKVOICE_STAR_WARS && s->ticks<m->pickup)
            s->stress=.91f+.04f*s->index;
        if (s->tune==DUCKVOICE_PAW_PATROL && (beat==12 || beat==36))
            s->stress=1.f; /* backbeat, still just one voice */
        if (s->tune==DUCKVOICE_LET_IT_GO && n.midi==80)
            s->stress=1.f;
        /* Lean into the long syllable of a pair, not its pickup. */
        if (legato_tune(s->tune)) {
            if (n.ticks<=6) s->stress*=.81f;
            else if (n.ticks>=18 && beat!=0) s->stress=.96f;
        }
        if (s->tune==DUCKVOICE_HAKUNA_MATATA && beat%12) s->stress*=.82f;
        /* Give the two calls a firm landing and the ascending line a swell. */
        if (s->tune==DUCKVOICE_PAW_PATROL_HOOK && beat==24) s->stress=1.f;
        if (s->tune==DUCKVOICE_LET_IT_GO_HOOK && n.ticks==12)
            s->stress=beat==0 ? .71f : .86f;
    }
    s->start=s->next;
    s->ticks+=n.ticks;
    s->next=song_time(s->ticks,m->bpm);
    s->midi=n.midi;
    if (s->midi) s->frequency=440.f*exp2f(((float)n.midi-69.f)/12.f);
}

int duckvoice_song_start(duckvoice_song *s, duckvoice_tune tune)
{
    if (!s) return -1;
    memset(s,0,sizeof *s);
    if ((unsigned)tune>=DUCKVOICE_SONGS) return -1;
    const melody *m=&songs[tune];
    duckvoice_start(&s->voice,tune==DUCKVOICE_LULLABY ? DUCKVOICE_SLEEPY :
                    DUCKVOICE_EXCITED,m->accent);
    s->tune=tune;
    s->bpm=m->bpm;
    unsigned ticks=0;
    for (unsigned i=0;i<m->count;i++) {
        if (i==m->section_b) s->section_b=song_time(ticks,m->bpm);
        ticks+=m->notes[i].ticks;
    }
    s->voice.length=song_time(ticks,m->bpm);
    begin_note(s);
    if (s->midi) s->voice.hz=s->frequency;
    return 0;
}

static void sing_qua(duckvoice_song *s)
{
    duckvoice *v=&s->voice;
    reset_source(v);
    if (!s->midi) return;
    float ms=(float)(v->position-s->start)/MS;
    float duration=(float)(s->next-s->start)/MS;
    const melody *m=&songs[s->tune];
    int cartoon=s->tune>=DUCKVOICE_PEPPA && s->tune<=DUCKVOICE_SPONGEBOB;
    int legato=legato_tune(s->tune);
    unsigned ticks=m->notes[s->index].ticks;
    float gap=fminf(85.f,duration*m->gap);
    /* Put space between short hops and between calls without shortening
     * the written measure or inserting extra syllables on held notes. */
    if ((s->tune==DUCKVOICE_PEPPA || s->tune==DUCKVOICE_PEPPA_HOOK ||
         s->tune==DUCKVOICE_SPONGEBOB) && ticks<=18)
        gap=duration*m->gap;
    if (s->tune==DUCKVOICE_BLUEY && s->start>=s->section_b &&
        s->ticks%m->bar==0)
        gap=.28f*duration;
    if (s->tune==DUCKVOICE_BLUEY_HOOK && s->ticks%(2*m->bar)==0)
        gap=.32f*duration; /* room to answer every two bars */
    if (s->tune==DUCKVOICE_PAW_PATROL_HOOK && ticks==24)
        gap=.24f*duration;
    float length=duration-gap;
    if (ms>=length) return;

    /* Short /k/ release, rounded /w/, then hold the open vowel. Even on
     * long notes the beak opens quickly. Only the sustain stretches. */
    float u=ms/length;
    float release=fminf(legato ? 19.f : 32.f,.15f*length);
    float scoop=cartoon ? .035f : .11f;
    if (ms<release) {
        /* Start at the release of the velar stop. The preceding note
         * already left space for the closed part of the consonant. */
        float attack=legato ? .74f : 1.25f;
        consonant(v,'k','w',.53f*release+.47f*ms,release,attack*s->stress);
        v->pitch=(1.f-scoop)*s->frequency;
        return;
    }
    ms-=release;
    length-=release;
    /* A pickup can last less than 100 ms. Finish the glide early enough
     * to leave a voiced centre, without cutting the /k/ release. */
    int short_note=s->section_b && duration<(cartoon ? 310.f : 210.f);
    float open=short_note ? ease(unit((ms-6.f)/(.27f*length))) :
                            ease(unit((ms-11.f)/fminf(76.f,.39f*length)));
    float fade=ease(unit((length-ms)/fminf(.32f*length,125.f)));
    float bill=open*(.77f+.23f*fade);
    const mouth w={0,305,680,2120,.42f,.29f};
    const mouth a={0,738,1275,2460,1,1};
    mouth vowel=interpolate(w,a,bill);
    float ripple=sinf(2*PI*5.6f*ms*.001f);
    vowel.f1+=32.f*sinf(PI*u)+10.f*ripple;
    float level=s->stress*ease(unit(ms/13.f))*fade*(1-.29f*u);
    level*=vowel.loudness*(.88f+.12f*sinf(PI*u)+.09f*sinf(2*PI*u));
    /* Give sustained vowels a softer tail without adding a second attack. */
    if (cartoon && ticks>=18)
        level*=1.f-(legato ? .20f : .33f)*ease(unit((u-.25f)/.55f));
    phonate(v,vowel,s->frequency,level,short_note ? .038f : .082f,u,0);
    /* At low pitch fewer glottal closures excite the tract. Reduce the
     * unpitched air on the sustained vowel, keeping the consonant intact. */
    if (s->section_b && s->frequency<250.f) {
        float low=unit((250.f-s->frequency)/70.f);
        v->air*=1-.48f*low;
        v->reed*=1-.27f*low;
    }
    /* Keep the duck's timbre but replace speech prosody with a tuned
     * sustain, a little scoop on the attack and delayed vibrato. */
    float vibrato=cartoon ? .006f : s->section_b ? .009f : .014f;
    /* Peppa's clipped notes already fade near the middle of the beat.
     * Release the vowel there without bending the perceived note flat. */
    float drop=s->tune==DUCKVOICE_PEPPA_HOOK && ticks<=18 ? .008f : .067f;
    v->pitch=s->frequency*(1.f-scoop*(1-open)-drop*(1-fade)
                         +vibrato*ripple*ease(unit((ms-55.f)/140.f)));
    if (ms<19) v->air+=.105f*s->stress*(1-ms/19.f);
}

uint32_t duckvoice_song_render(duckvoice_song *s, int16_t *out, uint32_t capacity)
{
    if (!s || !out) return 0;
    duckvoice *v=&s->voice;
    uint32_t n=v->length-v->position;
    if (n>capacity) n=capacity;
    for (uint32_t i=0;i<n;i++) {
        if (!(v->position%MS)) sing_qua(s);
        /* A long period magnifies pulse timing errors in higher harmonics. */
        out[i]=sample(v,s->section_b && s->frequency<250.f ? .045f : .12f);
        v->position++;
        if (v->position==s->next && v->position<v->length) {
            s->index++;
            begin_note(s);
        }
    }
    return n;
}
