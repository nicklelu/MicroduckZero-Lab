/* Internal pronunciation data for duckvoice.c. One byte per phone.
 * a cat, A hot, V cup, @ ago, E bed, I sit, i see, O law, U put, u blue,
 * R bird, Y my, W now, e day, o go, B boy. S sh, C ch, j judge, Z vision,
 * T thin, D this, N sing, y yes. A prime marks a noninitial stressed vowel. */
#ifndef MICRODUCK_ENGLISH_H
#define MICRODUCK_ENGLISH_H

static const struct {const char *word, *sounds;} lexicon[] = {
    {"a","@"},{"an","@n"},{"the","D@"},{"and","and"},{"or","Or"},{"as","az"},
    {"at","at"},{"in","In"},{"of","@v"},{"to","tu"},{"is","Iz"},{"are","Ar"},
    {"am","am"},{"i","Y"},{"i'm","Ym"},{"i'll","Yl"},{"i've","Yv"},{"i'd","Yd"},
    {"you","yu"},{"you're","yUr"},{"you'll","yul"},{"your","yOr"},{"yours","yOrz"},
    {"it","It"},{"it's","Its"},{"its","Its"},{"he","hi"},{"she","Si"},{"we","wi"},
    {"they","De"},{"my","mY"},{"me","mi"},{"mine","mYn"},{"his","hIz"},{"him","hIm"},
    {"her","hR"},{"us","Vs"},{"our","Wr"},{"their","DEr"},{"them","DEm"},{"this","DIs"},
    {"that","Dat"},{"that's","Dats"},{"these","Diz"},{"those","Doz"},{"there","DEr"},
    {"here","hIr"},{"now","nW"},{"then","DEn"},{"with","wIT"},{"for","fOr"},{"from","frVm"},
    {"on","An"},{"by","bY"},{"so","so"},{"out","Wt"},{"off","Of"},{"up","Vp"},{"down","dWn"},
    {"be","bi"},{"been","bIn"},{"was","wVz"},{"have","hav"},{"had","had"},{"has","haz"},
    {"do","du"},{"did","dId"},{"does","dVz"},{"don't","dont"},{"not","nAt"},{"no","no"},
    {"can","kan"},{"can't","kant"},{"could","kUd"},{"would","wUd"},{"should","SUd"},
    {"will","wIl"},{"want","wAnt"},{"need","nid"},{"let","lEt"},{"let's","lEts"},
    {"lets","lEts"},{"just","jVst"},{"too","tu"},{"but","bVt"},{"all","Ol"},{"some","sVm"},
    {"how","hW"},{"what","wVt"},{"what's","wVts"},{"why","wY"},{"where","wEr"},
    {"who","hu"},{"when","wEn"},{"which","wIC"},{"about","@b'Wt"},{"really","rIli"},
    {"hi","hY"},{"hey","he"},{"hello","h@l'o"},{"world","wRld"},{"good","gUd"},
    {"morning","mOrnIN"},{"afternoon","aftRn'un"},{"evening","ivnIN"},{"night","nYt"},
    {"goodnight","gUdn'Yt"},{"goodbye","gUdb'Y"},{"bye","bY"},{"see","si"},{"soon","sun"},
    {"later","letR"},{"tomorrow","t@m'Aro"},{"today","t@d'e"},{"meet","mit"},{"nice","nYs"},
    {"welcome","wElk@m"},{"home","hom"},{"back","bak"},{"yes","yEs"},{"yeah","ya"},
    {"okay","ok'e"},{"ok","ok'e"},{"please","pliz"},{"thank","TaNk"},{"thanks","TaNks"},
    {"sorry","sAri"},{"well","wEl"},{"done","dVn"},{"great","gret"},{"job","jAb"},
    {"dear","dIr"},{"friend","frEnd"},{"friends","frEndz"},{"love","lVv"},{"like","lYk"},
    {"miss","mIs"},{"kiss","kIs"},{"hug","hVg"},{"best","bEst"},{"very","vEri"},
    {"duck","dVk"},{"ducks","dVks"},{"ducky","dVki"},{"duckling","dVklIN"},
    {"micro","mYkro"},{"microduck","mYkrodVk"},{"voice","vBs"},{"duckvoice","dVkvBs"},
    {"robot","robAt"},{"quack","kwak"},{"quacking","kwakIN"},{"quacks","kwaks"},
    {"cute","kyut"},{"little","lIt@l"},{"small","smOl"},{"big","bIg"},{"tiny","tYni"},
    {"baby","bebi"},{"sweet","swit"},{"dreams","drimz"},{"dream","drim"},
    {"happy","hapi"},{"birthday","bRTde"},{"excited","Iks'YtId"},{"curious","kyUri@s"},
    {"angry","aNgri"},{"sad","sad"},{"sleepy","slipi"},{"tired","tYrd"},{"hungry","hVNgri"},
    {"sleep","slip"},{"bed","bEd"},{"wake","wek"},{"feel","fil"},{"feeling","filIN"},
    {"play","ple"},{"playing","pleIN"},{"game","gem"},{"again","@g'En"},
    {"go","go"},{"goes","goz"},{"going","goIN"},{"come","kVm"},{"coming","kVmIN"},
    {"get","gEt"},{"got","gAt"},{"one","wVn"},{"more","mOr"},{"time","tYm"},
    {"ready","rEdi"},{"set","sEt"},{"start","stArt"},{"stop","stAp"},{"wait","wet"},
    {"ball","bOl"},{"kick","kIk"},{"catch","kaC"},{"throw","Tro"},{"run","rVn"},
    {"fast","fast"},{"faster","fastR"},{"slow","slo"},{"walk","wOk"},{"walking","wOkIN"},
    {"fly","flY"},{"swim","swIm"},{"jump","jVmp"},{"dance","dans"},{"sing","sIN"},
    {"fall","fOl"},{"fell","fEl"},{"help","hElp"},{"stand","stand"},{"sit","sIt"},
    {"follow","fAlo"},{"turn","tRn"},{"left","lEft"},{"right","rYt"},{"around","@r'Wnd"},
    {"look","lUk"},{"watch","wAC"},{"listen","lIs@n"},{"hear","hIr"},{"say","se"},
    {"speak","spik"},{"talk","tOk"},{"english","INglIS"},{"name","nem"},{"water","wOtR"},
    {"food","fud"},{"eat","it"},{"bread","brEd"},{"fish","fIS"},{"sun","sVn"},
    {"cool","kul"},{"fun","fVn"},{"wow","wW"},{"oh","o"},{"yay","ye"},{"ouch","WC"},
    {"beautiful","byut@f@l"},{"yellow","yElo"},{"blue","blu"},{"green","grin"},
    {"red","rEd"},{"brown","brWn"},{"quick","kwIk"},{"fox","fAks"},{"jumps","jVmps"},
    {"over","ovR"},{"lazy","lezi"},{"dog","dOg"},{"cat","kat"},{"people","pip@l"},
    {"day","de"},{"every","Evri"},{"everyone","EvriwVn"},{"everything","EvriTIN"},
    {"always","Olwez"},{"something","sVmTIN"},{"know","no"},{"think","TINk"},
    {"make","mek"},{"give","gIv"},{"take","tek"},{"try","trY"},{"find","fYnd"},
    {"test","tEst"},{"testing","tEstIN"},{"sound","sWnd"},{"sounds","sWndz"},
    {"zero","zIro"},{"two","tu"},{"three","Tri"},{"four","fOr"},{"five","fYv"},
    {"once","wVns"},{"twice","twYs"},{"first","fRst"},{"last","last"},{"second","sEk@nd"},
    {"long","lON"},{"short","SOrt"},{"new","nu"},{"year","yIr"},
    {"apple","ap@l"},{"orange","OrInj"},{"juice","jus"},{"coffee","kOfi"},{"tea","ti"},
    {"chocolate","CAkl@t"},{"ice","Ys"},{"cream","krim"},{"pizza","pits@"},{"eating","itIN"},
    {"bird","bRd"},{"mouse","mWs"},{"bear","bEr"},{"panda","pand@"},
    {"rabbit","rabIt"},{"bunny","bVni"},{"kitty","kIti"},{"puppy","pVpi"},{"pig","pIg"},
    {"chicken","CIk@n"},{"frog","frOg"},{"zoo","zu"},{"mom","mAm"},{"dad","dad"},
    {"mommy","mAmi"},{"daddy","dadi"},{"boy","bB"},{"girl","gRl"},{"buddy","bVdi"},
    {"kid","kId"},{"kids","kIdz"},{"family","fam@li"},{"darling","dArlIN"},
    {"myself","mYs'Elf"},{"together","t@g'EDR"},{"much","mVC"},{"many","mEni"},
    {"also","Olso"},{"only","onli"},{"other","VDR"},{"another","@n'VDR"},{"any","Eni"},
    {"everybody","EvribAdi"},{"surprise","sRpr'Yz"},
    {"amazing","@m'ezIN"},{"awesome","Os@m"},{"fine","fYn"},{"better","bEtR"},
    {"pretty","prIti"},{"funny","fVni"},{"smart","smArt"},{"lovely","lVvli"},
    {"cloud","klWd"},{"sky","skY"},{"sunny","sVni"},{"rain","ren"},{"rainy","reni"},
    {"weather","wEDR"},{"outside","Wts'Yd"},{"inside","Ins'Yd"},{"far","fAr"},
    {"forward","fOrwRd"},{"backward","bakwRd"},
    {"keep","kip"},{"stay","ste"},{"roll","rol"},{"rollover","rolovR"},{"move","muv"},
    {"moving","muvIN"},{"dancing","dansIN"},{"laugh","laf"},
    {"smile","smYl"},{"laughing","lafIN"},{"cry","krY"},{"crying","krYIN"},
    {"call","kOl"},{"tell","tEl"},{"show","So"},{"read","rid"},{"write","rYt"},
    {"said","sEd"},{"says","sEz"},{"saw","sO"},{"put","pUt"},
    {"through","Tru"},{"though","Do"},{"enough","In'Vf"},
    {"nothing","nVTIN"},{"because","bIk'Oz"},{"before","bIf'Or"},{"after","aftR"},
    {"if","If"},{"you've","yuv"},{"isn't","Iz@nt"},{"won't","wont"},
    {"didn't","dId@nt"},{"we're","wIr"},{"she's","Siz"},{"he's","hiz"},{"there's","DErz"},
    {"music","myuzIk"},{"song","sON"},{"computer","k@mp'yutR"},{"code","kod"},
    {"ai","eY"},{"openai","op@neY"},{"six","sIks"},{"seven","sEv@n"},{"eight","et"},{"nine","nYn"},{"ten","tEn"}
};

static const char *const digit_names[]={"zIro","wVn","tu","Tri","fOr","fYv","sIks","sEv@n","et","nYn"};
static const char *const letter_names[]={
    "e","bi","si","di","i","Ef","ji","eC","Y","je","ke","El","Em","En","o",
    "pi","kyu","Ar","Es","ti","yu","vi","dVb@lyu","Eks","wY","zi"
};

static int in_set(char c, const char *set) { return c && strchr(set,c)!=NULL; }
static int is_vowel(char c) { return in_set(c,"aAV@EIiOUuRYWeoB"); }
static int letter(char c) { return c>='a' && c<='z'; }

/* Longest matching group first. These are fallbacks, not a claim that
 * English orthography unambiguously determines pronunciation. */
static const struct {const char *letters, *sounds;} groups[]={
    {"ough","Vf"},{"ight","Yt"},{"tion","S@n"},{"sion","Z@n"},{"tch","C"},{"igh","Y"},{"ing","IN"},
    {"dge","j"},{"air","Er"},{"ear","Ir"},{"ch","C"},{"sh","S"},{"th","T"},
    {"ph","f"},{"ck","k"},{"qu","kw"},{"wh","w"},{"ng","N"},{"ai","e"},
    {"ay","e"},{"ea","i"},{"ee","i"},{"ie","i"},{"ey","i"},{"oa","o"},
    {"oo","u"},{"oi","B"},{"oy","B"},{"ou","W"},{"ow","W"},{"au","O"},
    {"aw","O"},{"ew","u"},{"ar","Ar"},{"er","R"},{"ir","R"},{"ur","R"}
};

static void spell(const char *p, char *out)
{
    const char *start=p;
    if (!p[1]) {
        strcpy(out,letter_names[*p-'a']);
        return;
    }
    if ((*p=='k' && p[1]=='n') || (*p=='w' && p[1]=='r')) ++p;
    int vowel=0;
    while (*p) {
        if (*p=='\'') { ++p; continue; }
        if (*p=='e' && !p[1] && vowel) break;
        unsigned i;
        for (i=0;i<COUNT(groups);i++) {
            size_t n=strlen(groups[i].letters);
            if (strncmp(p,groups[i].letters,n)) continue;
            for (const char *q=groups[i].sounds;*q;q++) {
                vowel|=is_vowel(*q);
                *out++=*q;
            }
            p+=n;
            break;
        }
        if (i<COUNT(groups)) continue;
        char c=*p++, next=*p;
        const char *vowels="aeiou";
        const char *v=strchr(vowels,c);
        if (v) {
            int lengthen=next && !in_set(next,"aeiouwxy") && p[1]=='e' &&
                         (!p[2] || !strcmp(p+2,"s") || !strcmp(p+2,"d"));
            c=(lengthen ? "eiYou" : "aEIAV")[v-vowels];
            vowel=1;
        } else {
            int soft=in_set(next,"eiy");
            if (c=='c') c=soft ? 's' : 'k';
            else if (c=='g' && soft) c='j';
            else if (c=='q') c='k';
            else if (c=='x') { *out++='k'; c='s'; }
            else if (c=='y' && p>start+1) { c=vowel ? 'i' : 'Y'; vowel=1; }
            if (next==p[-1]) p++;
        }
        *out++=c;
    }
    *out=0;
}
#endif
