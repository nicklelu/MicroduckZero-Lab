/* Host-only WAV exporter. Run in the desired output directory. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "duckvoice.h"

static void u16(FILE *f, uint16_t x)
{
    fputc(x&255,f);
    fputc(x>>8,f);
}

static void u32(FILE *f, uint32_t x)
{
    u16(f,(uint16_t)x);
    u16(f,(uint16_t)(x>>16));
}

static FILE *wav(const char *name, uint32_t length)
{
    FILE *f=name ? fopen(name,"wb") : stdout;
    if (!f) {
        perror(name);
        exit(EXIT_FAILURE);
    }
    fputs("RIFF",f);
    u32(f,36+2*length);
    fputs("WAVEfmt ",f);
    u32(f,16);
    u16(f,1);
    u16(f,1);
    u32(f,DUCKVOICE_RATE);
    u32(f,2*DUCKVOICE_RATE);
    u16(f,2);
    u16(f,16);
    fputs("data",f);
    u32(f,2*length);
    return f;
}

static void finish(FILE *f)
{
    if (ferror(f) || fclose(f)!=0) {
        fputs("Error writing audio demo\n",stderr);
        exit(EXIT_FAILURE);
    }
}

static const char *const names[]={"excited","curious","sad","sleepy"};

/* Host bridge. Text arrives on stdin only. stdout is always a WAV on
 * success, stderr carries byte offsets of rule-based pronunciations. */
static int speak(const char *mood, const char *accent)
{
    int i=0;
    while (i<DUCKVOICE_MOODS && strcmp(mood,names[i])) i++;
    char *end;
    long strength=strtol(accent,&end,10);
    if (i==DUCKVOICE_MOODS || end==accent || *end || strength<0 || strength>100) return 2;
    char text[DUCKVOICE_TEXT_MAX+1];
    size_t size=fread(text,1,sizeof text,stdin);
    if (ferror(stdin) || size==sizeof text || memchr(text,0,size)) return 2;
    text[size]=0;
    duckvoice_text speech;
    if (duckvoice_text_start(&speech,text,(duckvoice_mood)i,strength/100.f)) return 2;
    for (size_t j=0;j<size;j++)
        if (speech.guessed[j]) fprintf(stderr,"%zu\n",j);
    FILE *f=wav(NULL,speech.voice.length);
    int16_t pcm[240];
    uint32_t n;
    while ((n=duckvoice_text_render(&speech,pcm,240))!=0)
        for (uint32_t j=0;j<n;j++) u16(f,(uint16_t)pcm[j]);
    finish(f);
    return EXIT_SUCCESS;
}

/* Export the exact note boundaries from the renderer along with the WAV. */
static int sing(const char *name)
{
    unsigned i=0;
    while (i<DUCKVOICE_SONGS && strcmp(name,duckvoice_song_id((duckvoice_tune)i))) i++;
    duckvoice_song s;
    if (duckvoice_song_start(&s,(duckvoice_tune)i)) return 2;
    FILE *f=wav(NULL,s.voice.length);
    int16_t pcm[240];
    fprintf(stderr,"{\"bpm\":%u,\"rate\":%d,\"sectionB\":%u,\"cues\":[",
            s.bpm,DUCKVOICE_RATE,(unsigned)s.section_b);
    while (s.voice.position<s.voice.length) {
        if (s.voice.position==s.start)
            fprintf(stderr,"%s[%u,%u]",s.start ? "," : "",(unsigned)s.start,s.midi);
        uint32_t remaining=s.next-s.voice.position;
        uint32_t n=duckvoice_song_render(&s,pcm,remaining<240 ? remaining : 240);
        for (uint32_t j=0;j<n;j++) u16(f,(uint16_t)pcm[j]);
    }
    fputs("]}\n",stderr);
    finish(f);
    return EXIT_SUCCESS;
}

int main(int argc, char **argv)
{
    if (argc==2 && !strcmp(argv[1],"--list-songs")) {
        for (unsigned i=0;i<DUCKVOICE_SONGS;i++)
            puts(duckvoice_song_id((duckvoice_tune)i));
        return EXIT_SUCCESS;
    }
    if (argc==3 && !strcmp(argv[1],"--song")) return sing(argv[2]);
    if (argc==4 && !strcmp(argv[1],"--speak")) return speak(argv[2],argv[3]);
    if (argc!=1) return 2;
    const char *variants[]={"light","duck","bold"};
    const float amounts[]={0,.65f,1};
    const uint32_t gap=DUCKVOICE_RATE*2/5;
    uint32_t total=gap*(DUCKVOICE_MOODS-1);
    duckvoice v;
    for (int i=0;i<DUCKVOICE_MOODS;++i) {
        duckvoice_start(&v,(duckvoice_mood)i,0);
        total+=v.length;
    }
    FILE *all=wav("four-moods.wav",total);
    for (int j=0;j<3;j++) {
        for (int i=0;i<DUCKVOICE_MOODS;++i) {
            char name[64];
            snprintf(name,sizeof name,"%s-%s.wav",variants[j],names[i]);
            duckvoice_start(&v,(duckvoice_mood)i,amounts[j]);
            FILE *f=wav(name,v.length);
            if (j==1 && i>0)
                for (uint32_t t=0;t<gap;t++) u16(all,0);
            int16_t pcm[240];
            uint32_t n;
            while ((n=duckvoice_render(&v,pcm,240))!=0) {
                for (uint32_t k=0;k<n;k++) {
                    u16(f,(uint16_t)pcm[k]);
                    if (j==1) u16(all,(uint16_t)pcm[k]);
                }
            }
            finish(f);
        }
    }
    finish(all);
    return EXIT_SUCCESS;
}
