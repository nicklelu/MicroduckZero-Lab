#include "duckvoice.h"
#include <assert.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

#define LIMIT (3*DUCKVOICE_RATE)
static int16_t pcm[LIMIT], streamed[LIMIT];

static double rms_ms(unsigned begin, unsigned end)
{
    const unsigned rate=DUCKVOICE_RATE/1000;
    double sum=0;
    for (unsigned j=begin*rate;j<end*rate;j++) sum+=(double)pcm[j]*pcm[j];
    return sqrt(sum/((end-begin)*rate));
}

/* Listen for separate events in the exported waveform, including the
 * low-energy gaps. An extra-long single call must not pass as two peeps. */
static void check_expression(duckvoice_mood mood, uint32_t n)
{
    switch (mood) {
    case DUCKVOICE_EXCITED:
        assert(n>1110*(DUCKVOICE_RATE/1000));
        assert(rms_ms(915,965)>3000 && rms_ms(1075,1110)>3000);
        assert(rms_ms(1027,1048)<1000);
        break;
    case DUCKVOICE_CURIOUS:
        assert(rms_ms(585,704)<300 && rms_ms(778,836)>1500);
        break;
    case DUCKVOICE_SAD:
        assert(rms_ms(30,75)>600 && rms_ms(125,165)>600 && rms_ms(98,115)<400);
        assert(2*rms_ms(740,760)<fmin(rms_ms(670,690),rms_ms(806,826)));
        break;
    case DUCKVOICE_SLEEPY:
        assert(n>2200*(DUCKVOICE_RATE/1000));
        assert(rms_ms(2165,2195)>500 && rms_ms(2165,2195)<rms_ms(450,500));
        break;
    default:
        assert(0);
    }
}

static void check_english(void)
{
    static duckvoice_text a, b;
    assert(duckvoice_text_start(&a,NULL,DUCKVOICE_SAD,0)<0);
    assert(duckvoice_text_start(&a,"!? -",DUCKVOICE_SAD,0)<0);
    assert(duckvoice_text_start(&a,"hi\xc3\xa9",DUCKVOICE_SAD,0)<0);
    assert(duckvoice_text_start(&a,"hi",DUCKVOICE_SAD,NAN)<0);
    uint32_t previous=0;
    for (int i=0;i<DUCKVOICE_MOODS;i++) {
        char input[]="Hello, little duck!";
        assert(!duckvoice_text_start(&a,input,(duckvoice_mood)i,.65f));
        memset(input,0,sizeof input);  /* The caller can reuse the text buffer. */
        uint32_t n=duckvoice_text_render(&a,pcm,LIMIT);
        assert(n==a.voice.length && n<LIMIT && n>previous);
        assert(!pcm[0] && !pcm[n-1] && rms_ms(300,900)>800);
        previous=n;
        assert(!duckvoice_text_start(&b,"HELLO, LITTLE DUCK!",(duckvoice_mood)i,.65f));
        for (uint32_t j=0;j<n;) {
            uint32_t got=duckvoice_text_render(&b,streamed+j,157);
            assert(got && got<=157 && j+got<=n);
            j+=got;
        }
        assert(!duckvoice_text_render(&b,streamed,1));
        assert(!memcmp(pcm,streamed,n*sizeof(*pcm)));
        assert(!duckvoice_text_start(&b,"Hello, little duck!",(duckvoice_mood)i,.37f));
        assert(duckvoice_text_render(&b,streamed,LIMIT)==n);
        assert(memcmp(pcm,streamed,n*sizeof(*pcm)));
    }
    /* Words outside the dictionary must change the sound, not collapse
     * to a placeholder. Same vowel, different consonant release. */
    assert(!duckvoice_text_start(&a,"Hi, teepa!",DUCKVOICE_CURIOUS,0));
    assert(!duckvoice_text_start(&b,"Hi, keepa!",DUCKVOICE_CURIOUS,0));
    assert(!a.guessed[0] && a.guessed[4] && b.guessed[4]);
    uint32_t n=duckvoice_text_render(&a,pcm,LIMIT);
    assert(n && duckvoice_text_render(&b,streamed,LIMIT)==n);
    assert(memcmp(pcm,streamed,n*sizeof(*pcm)));

    /* W expands to seven phones and a digit can adjoin it without a space. */
    char longest[DUCKVOICE_TEXT_MAX+2];
    for (unsigned i=0;i<DUCKVOICE_TEXT_MAX;i++) longest[i]=i%2 ? '7' : 'W';
    longest[DUCKVOICE_TEXT_MAX]=0;
    assert(!duckvoice_text_start(&a,longest,DUCKVOICE_SLEEPY,1));
    while (duckvoice_text_render(&a,pcm,LIMIT)) {}
    assert(a.voice.position==a.voice.length && a.voice.length>60*DUCKVOICE_RATE);
    longest[DUCKVOICE_TEXT_MAX]='!';
    longest[DUCKVOICE_TEXT_MAX+1]=0;
    assert(duckvoice_text_start(&a,longest,DUCKVOICE_SLEEPY,1)<0);
    assert(!duckvoice_text_render(&a,pcm,LIMIT));
}

static void check_songs(void)
{
    duckvoice_song a,b;
    assert(duckvoice_song_start(NULL,DUCKVOICE_JOY)<0);
    assert(duckvoice_song_start(&a,DUCKVOICE_SONGS)<0);
    assert(!duckvoice_song_id(DUCKVOICE_SONGS));
    assert(!duckvoice_song_render(&a,pcm,1));
    for (int i=0;i<DUCKVOICE_SONGS;i++) {
        assert(!duckvoice_song_start(&a,(duckvoice_tune)i));
        assert(!duckvoice_song_start(&b,(duckvoice_tune)i));
        assert(!duckvoice_song_render(&a,pcm,0));
        assert(a.start==0 && a.next>0);
        assert((a.midi==0)==(i==DUCKVOICE_GODFATHER));
        assert((a.section_b!=0)==(i>=DUCKVOICE_STAR_WARS));
        assert(a.section_b<a.voice.length);
        if (!a.midi) {
            /* The first beat is a rest. A new voice must not leak sound
             * from the preceding song or skip the pickup after that rest. */
            uint32_t end=a.next;
            assert(end<LIMIT && duckvoice_song_render(&a,pcm,end)==end);
            for (uint32_t t=0;t<end;t++) assert(!pcm[t]);
            assert(a.start==end && a.midi==67);
            assert(!duckvoice_song_start(&a,(duckvoice_tune)i));
        }
        /* A DAC may cross note boundaries partway through a block, or
         * request an amount that is not a multiple of one millisecond. */
        uint32_t n;
        while ((n=duckvoice_song_render(&a,pcm,LIMIT))>0) {
            for (uint32_t j=0;j<n;) {
                uint32_t got=duckvoice_song_render(&b,streamed+j,n-j<137 ? n-j : 137);
                assert(got && got<=137 && j+got<=n);
                j+=got;
                assert(b.start<=b.voice.position && b.voice.position<=b.next);
            }
            assert(!memcmp(pcm,streamed,n*sizeof(*pcm)));
        }
        assert(a.voice.position==a.voice.length && b.next==a.voice.length);
        assert(!duckvoice_song_render(&b,streamed,1));
    }
}

int main(void)
{
    check_songs();
    check_english();
    duckvoice voice;
    assert(duckvoice_start(NULL,DUCKVOICE_EXCITED,.65f)<0);
    assert(duckvoice_start(&voice,DUCKVOICE_MOODS,.65f)<0);
    assert(duckvoice_start(&voice,DUCKVOICE_SAD,NAN)<0);
    assert(duckvoice_start(&voice,DUCKVOICE_SAD,-.1f)<0);
    assert(duckvoice_start(&voice,DUCKVOICE_SAD,1.1f)<0);
    double energy[DUCKVOICE_MOODS]={0};
    uint32_t previous=0;
    for (int i=0;i<DUCKVOICE_MOODS;i++) {
        duckvoice_mood mood=(duckvoice_mood)i;
        assert(!duckvoice_start(&voice,mood,.65f));
        uint32_t n=duckvoice_render(&voice,pcm,LIMIT);
        assert(n==voice.length && n>previous && n<LIMIT);
        previous=n;
        for (uint32_t j=0;j<n;++j) {
            assert(abs(pcm[j])<=30800);
            energy[i]+=(double)pcm[j]*pcm[j]/n;
        }
        assert(energy[i]>1e6 && !pcm[0] && !pcm[n-1]);
        check_expression(mood,n);

        /* Irregular DAC refill lengths must not reset a pole, the pitch
         * contour, or noise state. Interleave an unrelated duck as well. */
        duckvoice other;
        assert(!duckvoice_start(&voice,mood,.65f));
        assert(!duckvoice_start(&other,DUCKVOICE_SLEEPY,1));
        assert(!duckvoice_render(&voice,streamed,0));
        streamed[n]=123;
        for (uint32_t j=0;j<n;) {
            int16_t scratch[39];
            duckvoice_render(&other,scratch,39);
            uint32_t got=duckvoice_render(&voice,streamed+j,137);
            assert(got && got<=137 && j+got<=n);
            j+=got;
        }
        assert(!duckvoice_render(&voice,streamed+n,1) && streamed[n]==123);
        assert(!memcmp(pcm,streamed,n*sizeof(*pcm)));

        /* Changing accent alone should preserve the word timings. */
        assert(!duckvoice_start(&voice,mood,0));
        assert(duckvoice_render(&voice,streamed,LIMIT)==n);
        assert(memcmp(pcm,streamed,n*sizeof(*pcm)));
        assert(!duckvoice_start(&voice,mood,1));
        assert(duckvoice_render(&voice,pcm,LIMIT)==n);
        check_expression(mood,n);
        assert(memcmp(pcm,streamed,n*sizeof(*pcm)));
    }
    assert(energy[DUCKVOICE_EXCITED]>energy[DUCKVOICE_CURIOUS]);
    assert(energy[DUCKVOICE_CURIOUS]>energy[DUCKVOICE_SAD]);
    assert(energy[DUCKVOICE_SAD]>energy[DUCKVOICE_SLEEPY]);
    return 0;
}
