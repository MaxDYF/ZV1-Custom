/* Minimal Linux syscalls for the freestanding QEMU test, never production. */
#include <stddef.h>
static long test_syscall(long n,long a,long b,long c) {
    register long r0 __asm__("r0")=a,r1 __asm__("r1")=b,r2 __asm__("r2")=c,r7 __asm__("r7")=n;
    __asm__ volatile("svc 0":"+r"(r0):"r"(r1),"r"(r2),"r"(r7):"memory","cc");return r0;
}
void *memcpy(void *d,const void *s,size_t n){unsigned char *a=d;const unsigned char *b=s;while(n--)*a++=*b++;return d;}
void *memset(void *d,int c,size_t n){unsigned char *a=d;while(n--)*a++=c;return d;}
static int memcmp(const void *a,const void *b,size_t n){const unsigned char *x=a,*y=b;while(n--){if(*x!=*y)return *x-*y;x++;y++;}return 0;}
static size_t strlen(const char *p){size_t n=0;while(p[n])n++;return n;}
static int strcmp(const char *a,const char *b){while(*a && *a==*b){a++;b++;}return *(const unsigned char *)a-*(const unsigned char *)b;}
static char *strcpy(char *d,const char *s){char *p=d;while((*p++=*s++)){}return d;}
static const char *strstr(const char *s,const char *q){size_t n=strlen(q);for(;*s;s++)if(strlen(s)>=n && !memcmp(s,q,n))return s;return 0;}
static int puts(const char *p){test_syscall(4,1,(long)p,strlen(p));test_syscall(4,1,(long)"\n",1);return 0;}
__attribute__((noreturn)) static void test_fail(unsigned line){char s[]="LCD_QEMU_FAIL 00000000\n";for(unsigned i=0;i<8;i++)s[14+i]="0123456789abcdef"[(line>>(28-i*4))&15];test_syscall(4,1,(long)s,sizeof(s)-1);test_syscall(1,1,0,0);for(;;){}}
#define assert(x) do{if(!(x))test_fail(__LINE__);}while(0)
#define abort() test_fail(__LINE__)
