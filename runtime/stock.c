/* Stock Linux client of Pollen's documented robot.* interface, API 79.
 * No policy loads, config writes, bindings, motor enables, velocity or raw
 * joint commands. One connection, at most one explicitly requested robot.do.
 * The daemon still owns the whole skill, even when this process exits. */
#define _POSIX_C_SOURCE 200809L
#include "stock.h"
#include <fcntl.h>
#include <math.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <time.h>
#include <unistd.h>
#define JSMN_STATIC
#define JSMN_STRICT
#define JSMN_PARENT_LINKS
#include "jsmn.h"

#define NAME_CAP 65
#define API "79"
static struct {
    int fd, count, seq;
    size_t used, pos;
    char buffer[8192], line[65536];
    jsmntok_t tokens[4096];
    int64_t last;
} rpc;

/* Tokens are valid for one line only. Keys and skill IDs are literal ASCII. */
static jsmntype_t type(int t) {
    return t>=0 && t<rpc.count ? rpc.tokens[t].type : JSMN_UNDEFINED;
}
static int copy(int t, char *out, size_t size) {
    if (!type(t)) return 0;
    jsmntok_t v=rpc.tokens[t];
    size_t n=(size_t)(v.end-v.start);
    if (n>=size) return 0;
    memcpy(out,rpc.line+v.start,n);
    out[n]=0;
    return 1;
}
static int eq(int t, jsmntype_t kind, const char *word) {
    if (type(t)!=kind) return 0;
    jsmntok_t v=rpc.tokens[t];
    return strlen(word)==(size_t)(v.end-v.start) &&
           !memcmp(rpc.line+v.start,word,strlen(word));
}
static int string(int t, const char *word) { return eq(t,JSMN_STRING,word); }
static int literal(int t, const char *word) { return eq(t,JSMN_PRIMITIVE,word); }
static int next(int t) {
    int i=t+1;
    while (i<rpc.count && rpc.tokens[i].start<rpc.tokens[t].end) i++;
    return i;
}
static int field(int obj, const char *key) {
    if (type(obj)!=JSMN_OBJECT) return -1;
    int found=-1;
    for (int i=obj+1;i<rpc.count && rpc.tokens[i].start<rpc.tokens[obj].end;) {
        if (type(i)!=JSMN_STRING || rpc.tokens[i].size!=1 || i+1>=rpc.count ||
            rpc.tokens[i+1].parent!=i) return -2;
        if (string(i,key)) {
            if (found!=-1) return -2;
            found=i+1;
        }
        i=next(i+1);
    }
    return found;
}
static int off(int obj,const char *key) {
    int t=field(obj,key);
    return t==-1 || literal(t,"false");
}
static double number(int t) {
    char buf[48], *end;
    if (type(t)!=JSMN_PRIMITIVE || !copy(t,buf,sizeof buf)) return NAN;
    double v=strtod(buf,&end);
    return end!=buf && !*end && isfinite(v) ? v : NAN;
}
static int valid_name(const char *name) {
    const char *allow="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-";
    size_t n=strlen(name);
    return n && n<NAME_CAP && name[0]!='-' && strspn(name,allow)==n &&
           strcmp(name,"stand") && strcmp(name,"walk") && strcmp(name,"held");
}
static int contains(int a,const char *name) {
    if (type(a)!=JSMN_ARRAY) return 0;
    int matches=0, end=next(a);
    for (int i=a+1;i<end;i=next(i)) if (string(i,name)) matches++;
    return matches==1;
}
static int64_t now_ns(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC,&ts)) return -1;
    return (int64_t)ts.tv_sec*1000000000+ts.tv_nsec;
}
static int64_t after_ms(int ms) { return now_ns()+(int64_t)ms*1000000; }

static int read_message(int64_t until) {
    size_t n=0;
    for (;;) {
        int64_t left=until-now_ns();
        if (left<=0) return 0;
        if (rpc.pos==rpc.used) {
            struct pollfd p={rpc.fd,POLLIN,0};
            if (poll(&p,1,(int)((left+999999)/1000000))<=0) return 0;
            ssize_t got=read(rpc.fd,rpc.buffer,sizeof rpc.buffer);
            if (got<=0) return 0;
            rpc.used=(size_t)got;
            rpc.pos=0;
        }
        char c=rpc.buffer[rpc.pos++];
        if (c=='\n') break;
        if (!c || n>=sizeof rpc.line-1) return 0;
        rpc.line[n++]=c;
    }
    rpc.line[n]=0;
    jsmn_parser parser;
    jsmn_init(&parser);
    rpc.count=jsmn_parse(&parser,rpc.line,n,rpc.tokens,sizeof rpc.tokens/sizeof *rpc.tokens);
    return type(0)==JSMN_OBJECT && next(0)==rpc.count &&
           string(field(0,"jsonrpc"),"2.0") && field(0,"error")==-1;
}

/* No retransmission on a missing response. An action may already be running. */
static int call(const char *method, const char *params) {
    char line[384], id[16];
    snprintf(id,sizeof id,"%d",++rpc.seq);
    int n=snprintf(line,sizeof line,
        "{\"jsonrpc\":\"2.0\",\"id\":%s,\"method\":\"%s\"%s%s}\n",
        id,method,params?",\"params\":":"",params?params:"");
    if (n<1 || (size_t)n>=sizeof line || write(rpc.fd,line,(size_t)n)!=n) return -1;
    int64_t until=after_ms(1200);
    while (read_message(until)) {
        if (field(0,"id")==-1 && string(field(0,"method"),"robot.state")) continue;
        if (!literal(field(0,"id"),id)) return -1;
        int result=field(0,"result");
        return type(result)==JSMN_OBJECT ? result : -1;
    }
    return -1;
}

static int healthy(void) {
    int h=call("robot.health",NULL), imu=field(h,"imu"), bus=field(h,"bus");
    return literal(field(h,"healthy"),"true") && off(h,"degraded") &&
           literal(field(imu,"ready"),"true") && off(imu,"missing") &&
           literal(field(imu,"consecutive_stale_blocks"),"0") &&
           literal(field(bus,"consecutive_errors"),"0") && field(bus,"missing")==-1;
}
static int vector3(int t,double z,double tolerance) {
    return type(t)==JSMN_ARRAY && rpc.tokens[t].size==3 &&
           fabs(number(t+1))<=tolerance && fabs(number(t+2))<=tolerance &&
           fabs(number(t+3)-z)<=tolerance;
}
static int state(void) {
    if (!read_message(after_ms(500)) || field(0,"id")!=-1 ||
        !string(field(0,"method"),"robot.state")) return -1;
    int s=field(0,"params"), safety=field(s,"safety");
    double ns=number(field(s,"t_ns"));
    int64_t now=now_ns();
    /* t_ns is CLOCK_MONOTONIC on this same board, stamped at sensor read. */
    if (!(ns>rpc.last && ns<=now && now-ns<150000000.0) ||
        !literal(field(safety,"fallen"),"false") || !literal(field(safety,"limp"),"false") ||
        !literal(field(safety,"picked_up"),"false") || type(field(s,"policy"))!=JSMN_STRING)
        return -1;
    rpc.last=(int64_t)ns;
    return s;
}
static int idle(int s) {
    int p=field(s,"policy"), m=field(s,"move");
    int gravity=field(field(s,"safety"),"gravity");
    return (string(p,"walk") || string(p,"stand")) &&
        vector3(field(m,"requested"),0,.001) && vector3(field(m,"applied"),0,.001) &&
        vector3(gravity,-1,.25) && number(gravity+3)<-.96 && off(s,"autonomous") &&
        field(s,"laser")==-1 && field(s,"follow")==-1 && field(s,"soccer")==-1 &&
        field(s,"theremin")==-1 && field(s,"chorale")==-1;
}

static int fail(const char *reason) { fprintf(stderr,"%s\n",reason); return 3; }

static int watch_skill(const char *name,double seconds) {
    char params[100], unwind[NAME_CAP+10];
    snprintf(params,sizeof params,"{\"skill\":\"%s\"}",name);
    snprintf(unwind,sizeof unwind,"%s:unwind",name);
    puts("Requesting one stock skill. Closing this terminal cannot cancel it.");
    fflush(stdout);
    int result=call("robot.do",params);
    if (literal(field(result,"accepted"),"false"))
        return fail("robotd refused the action. Check the stock controls and entry pose.");
    int seen=0, stable=0;
    if (literal(field(result,"accepted"),"true")) {
        int64_t deadline=after_ms(1500);
        while (now_ns()<deadline) {
            int s=state(), policy=field(s,"policy");
            if (s<0) break;
            if (string(policy,name) || string(policy,unwind)) {
                if (!seen) {
                    printf("Observed %s under stock control.\n",name);
                    fflush(stdout);
                    deadline=after_ms(3000+(int)(1000*seconds));
                }
                seen=1;
                stable=0;
            } else if (!idle(s)) break;
            else if (seen && ++stable>=5) {
                puts("Observed return to the configured idle gait. No policy settings changed.");
                return 0;
            }
        }
    }
    return fail("Could not confirm the skill and return to idle. It may still be active. Check the duck and stock status before retrying.");
}

static int stock_session(const char *name,int listing,int live) {
    int hello=call("hello","{\"api_version\":" API ",\"client\":\"microduck-zero\"}");
    if (!(number(field(hello,"api_version"))>0)) return fail("No compatible robotd hello.");
    int table=call("robot.skills",NULL), skills=field(table,"skills");
    if (type(skills)!=JSMN_ARRAY) return fail("Stock skills unavailable. Check robotctl policy list.");
    if (listing) puts("Configured stock skills from robotd (not native Zero):");
    double seconds=0;
    int matches=0, running=0, count=0;
    int end=next(skills);
    for (int i=skills+1;i<end;i=next(i)) {
        char id[NAME_CAP];
        int key=field(i,"name"), pose=field(i,"entry_pose"), u=field(i,"unwind_s");
        double d=number(field(i,"duration")), tail=u==-1?0:number(u);
        if (type(key)!=JSMN_STRING || !copy(key,id,sizeof id) || !valid_name(id)) continue;
        int ok=field(i,"error")==-1 && (pose==-1 || string(pose,"standing")) &&
               d>0 && tail>=0 && d+tail<=60;
        if (name && !strcmp(id,name)) { matches++; if (ok) seconds=d+tail; }
        if (ok && !strcmp(id,"running")) running++;
        if (listing) {
            if (ok) printf("  %-22s %.2f s + %.2f s unwind\n",id,d,tail);
            else printf("  %-22s unavailable for this client\n",id);
        }
        count++;
    }
    if (listing) {
        if (!count) puts("  No timed skills listed.");
        if (running!=1) puts("No unique usable skill named running. Check the exact names above.");
        puts("Use stock check NAME for a read-only readiness check.");
        return 0;
    }
    if (name && (matches!=1 || !seconds))
        return fail("No unique timed standing skill with that name. See stock list.");
    int p=call("robot.policies",NULL);
    if (!string(field(p,"mode"),"walk") || !literal(field(p,"enabled"),"true") ||
        !literal(field(p,"homed"),"true") || !literal(field(p,"sitting"),"false") ||
        field(p,"change_error")!=-1 || (name && !contains(field(p,"skills"),name)))
        return fail("Check walk mode, policy, standing pose and active skills in robotctl policy list.");
    if (!healthy()) return fail("Health, IMU or bus check failed. Check robotctl health.");
    int sub=call("robot.subscribe","{\"hz\":25}");
    if (!literal(field(sub,"accepted"),"true") || field(sub,"unavailable")!=-1 ||
        (name && !contains(field(sub,"skills"),name)))
        return fail("Stock policy or skill unavailable on the running daemon.");
    for (int i=0;i<5;i++) {
        int s=state();
        if (s<0 || !idle(s))
            return fail("Idle upright stance unconfirmed. Check the duck, neutral controls and current activity.");
    }
    if (!live) {
        puts("Observed idle walk/stand control. No action requested.");
        return 0;
    }
    if (!isatty(STDIN_FILENO) || now_ns()-rpc.last>=150000000)
        return fail("Terminal disconnected or stale telemetry. No action requested.");
    return watch_skill(name,seconds);
}

int mz_stock(int argc,char **argv) {
    int listing=argc==1 && !strcmp(argv[0],"list");
    int status=argc==1 && !strcmp(argv[0],"status");
    int check=argc==2 && !strcmp(argv[0],"check");
    int live=argc==3 && !strcmp(argv[0],"do") && !strcmp(argv[2],"--live");
    const char *name=(check || live) ? argv[1] : NULL;
    if ((!listing && !status && !check && !live) || (name && !valid_name(name)) ||
        (live && !isatty(STDIN_FILENO))) {
        fputs("Use stock list, stock status, stock check NAME or stock do NAME --live in a supervised terminal.\n",stderr);
        return 2;
    }
    const char *path="/run/robotd.sock";
#ifdef MZ_TEST
    path=getenv("MZ_TEST_STOCK");
    if (!path) return fail("No test socket configured.");
#endif
    struct sockaddr_un address={0};
    address.sun_family=AF_UNIX;
    if (strlen(path)>=sizeof address.sun_path) return fail("Socket path too long.");
    strcpy(address.sun_path,path);
    rpc.fd=socket(AF_UNIX,SOCK_STREAM,0);
    if (rpc.fd<0) return fail("Cannot create local stock client.");
    int result;
    if (fcntl(rpc.fd,F_SETFL,O_NONBLOCK)<0 ||
        connect(rpc.fd,(struct sockaddr *)&address,sizeof address)<0)
        result=fail("No stock connection. Check robotctl health and owner socket access.");
    else result=stock_session(name,listing,live);
    close(rpc.fd);
    return result;
}
