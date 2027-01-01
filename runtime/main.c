/* Native user-space runtime. The only output devices are aplay and local
 * request sockets. The client never sends joint targets or opens the bus. */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <math.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <unistd.h>
#include "actions.h"
#include "stock.h"
#include "duckvoice.h"

static const char *const motions[]=MZ_NAMES;
static const char *const moods[]={"excited","curious","sad","sleepy"};

static int help(void)
{
    puts("Microduck Zero Runtime " MZ_VERSION "\n"
         "  stock list | stock status | stock check NAME | stock do NAME --live\n"
         "  shadow ACTION | run ACTION --live  (native Zero needs integrated robotd)\n"
         "  doctor | status | restore | list | version\n"
         "  say MOOD \"English phrase\" [accent 0..100]\n"
         "  sing SONG\n"
         "  Use --pcm before say or sing for 48 kHz mono signed 16-bit LE stdout.");
    return 2;
}

static int index_of(const char *s, const char *const *list, int count)
{
    for (int i=0;i<count;i++) if (!strcmp(s,list[i])) return i;
    return -1;
}

static const char *speaker(void)
{
    const char *override=getenv("MICRODUCK_AUDIO_DEVICE");
    if (override && *override) return override;
    FILE *f=fopen("/proc/asound/cards","r");
    char line[256];
    int found=0;
    if (f) {
        while (fgets(line,sizeof line,f)) if (strstr(line,"[aic3104")) found=1;
        fclose(f);
    }
    return found ? "plughw:aic3104" : "default";
}

static int audio(int argc, char **argv, int pcm)
{
    duckvoice_text text;
    duckvoice_song song;
    int speak=!strcmp(argv[0],"say");
    if (speak) {
        if (argc<3 || argc>4) return help();
        int mood=index_of(argv[1],moods,4);
        long accent=65;
        if (argc==4) {
            char *end;
            accent=strtol(argv[3],&end,10);
            if (!*argv[3] || *end || accent<0 || accent>100) return help();
        }
        if (mood<0 || duckvoice_text_start(&text,argv[2],(duckvoice_mood)mood,accent/100.f)) {
            fputs("Check mood and English text (1-120 ASCII characters).\n",stderr);
            return 2;
        }
    } else {
        if (argc!=2) return help();
        int id=0;
        while (id<DUCKVOICE_SONGS && strcmp(argv[1],duckvoice_song_id((duckvoice_tune)id))) id++;
        if (id==DUCKVOICE_SONGS || duckvoice_song_start(&song,(duckvoice_tune)id)) return help();
    }
    FILE *out=stdout;
    pid_t child=-1;
    if (!pcm) {
        int pipefd[2];
        if (pipe(pipefd)<0) return 1;
        child=fork();
        if (child<0) return 1;
        if (!child) {
            close(pipefd[1]);
            if (dup2(pipefd[0],STDIN_FILENO)<0) _exit(126);
            if (pipefd[0]!=STDIN_FILENO) close(pipefd[0]);
            execlp("aplay","aplay","-q","-D",speaker(),"-t","raw","-r","48000",
                   "-c","1","-f","S16_LE",(char*)NULL);
            perror("aplay"); _exit(127);
        }
        close(pipefd[0]);
        out=fdopen(pipefd[1],"wb");
        if (!out) { close(pipefd[1]); return 1; }
    }
    /* Fixed twofold interpolation with quarter gain for speaker previews. */
    int16_t buf[240];
    int previous=0, failed=0;
    for (;;) {
        unsigned count=speak ? duckvoice_text_render(&text,buf,240) :
                               duckvoice_song_render(&song,buf,240);
        if (!count) break;
        unsigned char bytes[960];
        for (unsigned j=0;j<count;j++) {
            uint16_t a=(uint16_t)((previous+buf[j])/8), b=(uint16_t)(buf[j]/4);
            previous=buf[j];
            bytes[j*4]=(unsigned char)a; bytes[j*4+1]=(unsigned char)(a>>8);
            bytes[j*4+2]=(unsigned char)b; bytes[j*4+3]=(unsigned char)(b>>8);
        }
        if (fwrite(bytes,4,count,out)!=count) { failed=1; break; }
    }
    if (fclose(out)) failed=1;
    if (!pcm) {
        int status;
        if (waitpid(child,&status,0)!=child || !WIFEXITED(status) || WEXITSTATUS(status))
            failed=1;
    }
    if (failed) fputs("Audio unavailable. Check aplay, mixer, permissions and the device.\n",stderr);
    return failed;
}

static int connect_local(void)
{
    struct sockaddr_un addr={0};
    addr.sun_family=AF_UNIX;
    const char *path=MZ_SOCKET;
#ifdef MZ_TEST
    if (getenv("MZ_TEST_SOCKET")) path=getenv("MZ_TEST_SOCKET");
#endif
    if (strlen(path)>=sizeof addr.sun_path) return -1;
    strcpy(addr.sun_path,path);
    int fd=socket(AF_UNIX,SOCK_STREAM,0);
    if (fd>=0 && connect(fd,(struct sockaddr *)&addr,sizeof addr)==0) return fd;
    if (fd>=0) close(fd);
    return -1;
}

/* One foreground client owns a short lease. robotd challenges it every tick.
 * A lost terminal, a stale reply or a typed line ends the session. */
static int request(char op, int doctor)
{
    int fd=connect_local();
    if (fd<0) {
        puts("Native Zero bridge unavailable (expected on stock firmware). No bridge command sent.\n"
             "For installed skills use stock list. No controller setting was changed.");
        return doctor ? 0 : 3;
    }
    if (write(fd,&op,1)!=1) return 3;
    int live=op>='A' && op<='Z', started=0;
    if (live) fputs("Press Enter to yield to the stock controller. Keep the terminal open.\n",stderr);
    for (;;) {
        struct pollfd p[]={{fd,POLLIN,0},{STDIN_FILENO,POLLIN,0}};
        if (poll(p,live?2:1,700)<=0) break;
        if (live && p[1].revents) {
            close(fd);
            return request('!',0);
        }
        unsigned char reply;
        if (!(p[0].revents&POLLIN) || read(fd,&reply,1)!=1) break;
        if (reply=='?') {
            if (write(fd,".",1)!=1) break;
            if (!started++) {
                puts(live ? "Requesting a Zero lease." : "Requesting shadow mode. No motor override.");
                fflush(stdout);
            }
            continue;
        }
        switch (reply) {
        case 'O': puts("Official controller selected. No Zero lease."); return 0;
        case 'Z': puts("Zero motion lease active."); return 0;
        case 'S': puts("Shadow computation active. Official controller selected."); return 0;
        case 'D': puts("Completed. Official controller selected."); return 0;
        case 'L': fputs("Live action not commissioned. Official controller unchanged.\n",stderr); return 4;
        case 'B': fputs("Another request owns the bridge. Check status.\n",stderr); return 4;
        case 'X': fputs("Bridge declined or aborted the action. Check status and robotctl health.\n",stderr); return 4;
        default: break;
        }
        break;
    }
    fputs("No confirmation from robotd. Check the robot and its stock controls.\n",stderr);
    return 3;
}

int main(int argc,char **argv)
{
    signal(SIGPIPE,SIG_IGN);
    if (argc<2) return help();
    const char *cmd=argv[1];
    if (argc==2 && !strcmp(cmd,"version")) { puts(MZ_VERSION); return 0; }
    if (!strcmp(cmd,"stock")) return mz_stock(argc-2,argv+2);
    if (argc==2 && !strcmp(cmd,"list")) {
        puts("Stock actions: use stock list on the duck to discover installed skills.");
        printf("Native Zero actions (developer bridge):");
        for (int i=0;i<MZ_COUNT;i++) printf(" %s",motions[i]);
        puts("");
        printf("Speech:");
        for (int i=0;i<4;i++) printf(" %s",moods[i]);
        printf("\nSongs:");
        for (int i=0;i<DUCKVOICE_SONGS;i++) printf(" %s",duckvoice_song_id((duckvoice_tune)i));
        puts(""); return 0;
    }
    if (argc==2 && !strcmp(cmd,"doctor")) {
        puts("Microduck Zero " MZ_VERSION);
        char *list[]={"list"};
        int stock=mz_stock(1,list);
        int r=request('?',1);
        printf("Speaker device: %s\n",speaker());
        fflush(stdout);
        pid_t child=fork();
        if (child==0) { execlp("aplay","aplay","-l",(char*)NULL); _exit(127); }
        int status;
        int bad=child<0 || waitpid(child,&status,0)!=child || !WIFEXITED(status) || WEXITSTATUS(status);
        if (bad) fputs("Cannot list playback devices. Check aplay -l.\n",stderr);
        return bad?1:(stock?stock:r);
    }
    if (argc==2 && !strcmp(cmd,"status")) return request('?',0);
    if (argc==2 && !strcmp(cmd,"restore")) return request('!',0);
    if (!strcmp(cmd,"run") || !strcmp(cmd,"shadow")) {
        int live=!strcmp(cmd,"run");
        if (argc!=(live?4:3) || (live && strcmp(argv[3],"--live"))) return help();
        int id=index_of(argv[2],motions,MZ_COUNT);
        if (id<0) return help();
        if (live && !isatty(STDIN_FILENO)) {
            fputs("Live trials require a supervised interactive terminal.\n",stderr);
            return 2;
        }
        return request((char)((live?'A':'a')+id),0);
    }
    int pcm=!strcmp(cmd,"--pcm");
    if (pcm && argc<3) return help();
    cmd=argv[1+pcm];
    if (!strcmp(cmd,"say") || !strcmp(cmd,"sing")) return audio(argc-1-pcm,argv+1+pcm,pcm);
    return help();
}
