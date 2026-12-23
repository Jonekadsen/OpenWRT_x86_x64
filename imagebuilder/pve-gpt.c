// x86-64 little endian only. Reject everything except the reviewed ptgen geometry.
#define _GNU_SOURCE
#include <fcntl.h>
#include <linux/blkpg.h>
#include <linux/fs.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>
typedef uint64_t u64;
typedef uint32_t u32;
typedef unsigned char byte;
#define require(x) do { if (!(x)) { fprintf(stderr,"pve-gpt: refused %s at %d\n",#x,__LINE__); exit(1); } } while(0)
struct __attribute__((packed)) header {
    byte sig[8]; u32 version,length,crc,reserved;
    u64 self,peer,first,last; byte guid[16];
    u64 table; u32 count,stride,sum; byte pad[420];
};
struct entry { byte type[16],id[16]; u64 start,end; byte rest[80]; };
struct primary { byte mbr[512]; struct header h; struct entry e[128]; };
struct secondary { struct entry e[128]; struct header h; };
_Static_assert(sizeof(struct primary)==34*512,"bad layout");
static u32 crc(const void *data,size_t n) {
    const byte *p=data;
    u32 x=~0u;
    while(n--) {
        x^=*p++;
        for(int i=0;i<8;i++) x=(x>>1)^((x&1)?0xedb88320:0);
    }
    return ~x;
}
static int zero(const void *buf,size_t n) {
    const byte *p=buf;
    while(n--) if(*p++) return 0;
    return 1;
}
static void read_at(int fd,void *p,size_t n,u64 pos) {
    require(pread(fd,p,n,pos)==(ssize_t)n);
}
static void write_at(int fd,const void *p,size_t n,u64 pos) {
    require(pwrite(fd,p,n,pos)==(ssize_t)n && !fsync(fd));
    byte check[sizeof(struct primary)];
    require(n<=sizeof check);
    read_at(fd,check,n,pos);
    require(!memcmp(p,check,n));
}
static void seal(struct header *h) { h->crc=0; h->crc=crc(h,92); }
static struct header mirror(struct header h) {
    h.self=h.peer; h.peer=1; h.table=h.self-32; seal(&h);
    return h;
}
static void validate(struct primary *p,struct secondary *s,int fd,u64 last) {
    struct header h=p->h;
    u32 size;
    memcpy(&size,p->mbr+458,4);
    require(!memcmp(p->mbr+510,"\x55\xaa",2) && p->mbr[450]==238 &&
            !memcmp(p->mbr+454,"\1\0\0\0",4) && zero(p->mbr+462,48) && size==h.peer);
    seal(&h);
    require(!memcmp(h.sig,"EFI PART",8) && h.version==65536 && h.length==92);
    require(h.crc==p->h.crc);
    require(h.self==1 && h.table==2 && h.first==34);
    require(h.stride==128 && h.count==128);
    require(h.sum==crc(p->e,sizeof p->e));
    // Phase 3 ptgen reserved 32 sectors of entries + one header directly
    // after root. Phase 4 complete_gpt moved both to the padded image EOF.
    const u64 start=p->e[1].start;
    require(start==66048 || start==1049088);
    const u64 base_end=start+1024*2048-1;
    int legacy=start==66048 && h.peer==base_end+33;
    require((legacy || h.peer>=base_end+63) && h.peer<=last);
    require(h.last==h.peer-33);
    const byte linux_type[]={0xaf,0x3d,0xc6,0x0f,0x83,0x84,0x72,0x47,0x8e,0x79,0x3d,0x69,0xd8,0x47,0x7d,0xe4};
    const byte bios[]={0x48,0x61,0x68,0x21,0x49,0x64,0x6f,0x6e,0x74,0x4e,0x65,0x65,0x64,0x45,0x46,0x49};
    struct entry *e=p->e;
    require(!memcmp(e[0].type,linux_type,16) && !memcmp(e[1].type,linux_type,16) &&
            !memcmp(e[127].type,bios,16) && zero(e+2,125*128) &&
            e[127].start==34 && e[127].end==511 && e[0].start==512 && e[0].end==start-1 &&
            e[1].end>=base_end && e[1].end<=h.last &&
            !zero(e[1].id,16) && memcmp(e[0].id,e[1].id,16));
    if(fd>=0) read_at(fd,s,sizeof *s,(h.peer-32)*512);
    int blank=legacy && zero(s,sizeof *s);
    if(blank) {
        // Only the shipped ptgen primary, not general single-copy recovery.
        // Both CRCs were independently recomputed above. Pin the exact
        // partition IDs, attributes and header of the historical build.
        require(h.crc==0x22c95e23 && h.sum==0x28ea21ea);
        require(zero(h.pad,sizeof h.pad) && e[1].end==base_end);
        const byte guid[]={0x9a,0x26,0x84,0x95,0xc6,0x58,0x58,0x4b,0x8a,0x91,0x5e,0x94,0xc9,0x5c,0xe4,0x00};
        require(!memcmp(h.guid,guid,16) && !h.reserved);
        for(int i=0;i<128;i++) {
            if(i>1 && i<127) continue;
            require(!memcmp(e[i].id,guid,15) && e[i].id[15]==i+1);
            require(e[i].rest[0]==(i==0?4:0) && zero(e[i].rest+1,79));
        }
        require(last>=2163262);
    } else {
        struct header expected=mirror(h);
        require(!memcmp(&s->h,&expected,512) && !memcmp(s->e,e,sizeof s->e));
    }
    if(legacy) {
        // Reject foreign data anywhere in the proposed extension, including
        // the padded tail and destination GPT. No synthesized backup on disk
        // until the remaining device and filesystem checks have passed.
        static u64 gap[131072];
        for(u64 pos=(h.peer+1)*512;pos<(last+1)*512;pos+=sizeof gap) {
            u64 left=(last+1)*512-pos;
            size_t n=left<sizeof gap?left:sizeof gap;
            read_at(fd,gap,n,pos);
            u64 used=0;
            for(size_t i=0;i<n/8;i++) used|=gap[i];
            require(!used);
        }
        fprintf(stderr,"pve-gpt: verified Phase3 layout, peer=%llu last=%llu\n",
                (unsigned long long)h.peer,(unsigned long long)last);
    }
}
static u64 capacity(int fd) {
    u64 bytes;
#ifdef FIXTURE
    struct stat st;
    require(!fstat(fd,&st) && S_ISREG(st.st_mode));
    bytes=st.st_size;
#else
    int sector;
    require(!ioctl(fd,BLKSSZGET,&sector) && sector==512 && !ioctl(fd,BLKGETSIZE64,&bytes));
#endif
    require(bytes%512==0 && bytes>=2097152ULL*512 && bytes<=128ULL<<30);
    return bytes;
}
#include "pve-image.h"
int main(int argc,char **argv) {
    if(argc==3 && !strcmp(argv[1],"verify-full")) return readback(argv[2],0);
    if(argc==3 && !strcmp(argv[1],"verify-parts")) return readback(argv[2],1);
    if(argc==2 && !strcmp(argv[1],"candidate")) return candidate();
    require(argc==5);
    int apply=!strcmp(argv[1],"apply");
    require(apply || !strcmp(argv[1],"plan"));
    int fd=open(argv[2],apply?O_RDWR:O_RDONLY);
    int root=open(argv[3],O_RDONLY);
    require(fd>=0 && root>=0);
#ifndef FIXTURE
    struct stat st,part;
    require(!stat(access("/rom/etc/preinit",F_OK)?"/":"/rom",&st) && !fstat(root,&part) && st.st_dev==part.st_rdev);
    if(apply) {
        require(access("/overlay/upper",F_OK)!=0);
        struct stat disk;
        char path[128];
        snprintf(path,sizeof path,"/sys/dev/block/%u:%u/../dev",major(part.st_rdev),minor(part.st_rdev));
        FILE *fp=fopen(path,"r");
        unsigned ma,mi;
        require(fp && fscanf(fp,"%u:%u",&ma,&mi)==2 && !fclose(fp));
        require(!fstat(fd,&disk) && disk.st_rdev==makedev(ma,mi));
    }
#endif
    u64 last=capacity(fd)/512-1;
    struct primary p;
    struct secondary s,tail;
    read_at(fd,&p,sizeof p,0);
    validate(&p,&s,fd,last);
    u64 start=p.e[1].start, end=p.e[1].end, current=(end+1-start)*512;
    require(current==capacity(root));
    byte sb[8192];
    read_at(root,sb,sizeof sb,0);
    u64 offset;
    memcpy(&offset,sb+40,8);
    require(!memcmp(sb,"hsqs",4) && offset>0 && offset<current-8192);
    offset=(offset+65535)&~65535ULL;
    read_at(root,sb,sizeof sb,offset);
    u64 blocks=0;
    if(zero(sb,sizeof sb)) {
        // Never classify a lost F2FS superblock as a factory-empty volume.
        require(current==1073741824);
#ifndef FIXTURE
        static u64 buf[131072];
        for(u64 pos=offset;pos<current;pos+=sizeof buf) {
            size_t len=current-pos<sizeof buf?current-pos:sizeof buf;
            read_at(root,buf,len,pos);
            u64 nonzero=0;
            for(size_t i=0;i<len/8;i++) nonzero|=buf[i];
            require(!nonzero);
        }
#endif
    } else {
        require(!memcmp(sb+1024,"\x10\x20\xf5\xf2",4) && !memcmp(sb+1024,sb+5120,44));
        memcpy(&blocks,sb+1060,8);
        require(blocks==(current-offset)/4096);
    }
    int disabled=!strcmp(argv[4],"disabled"), automatic=!strcmp(argv[4],"auto");
    require(disabled || automatic || !strcmp(argv[4],"gpt-only"));
    u64 target=(last-32)/2048*2048-1;
    if(!automatic || target<end) target=end;
    int change=!disabled && (p.h.peer!=last || target!=end);
    if(change && p.h.peer!=last) {
        require(last-p.h.peer>=33 || (p.h.peer==2163232 && last==2163262 && zero(&s,sizeof s)));
        read_at(fd,&tail,sizeof tail,(last-32)*512);
        // A whole-disk sysupgrade can leave our previous valid secondary at EOF.
        if(!zero(&tail,sizeof tail)) {
            struct primary old=p;
            old.h.peer=last; old.h.last=last-33;
            // A verified legacy secondary may survive a complete 32 -> 512 MiB rewrite.
            // Match all GUIDs, types, padding, CRCs and the previous aligned end.
            if(start==1049088 && tail.e[1].start==66048) {
                require(end==start+2097152-1 && old.h.peer==last);
                require(tail.e[1].end==(last-32)/2048*2048-1);
                old.e[0].end=66047;
                old.e[1].start=66048;
            }
            old.e[1].end=tail.e[1].end;
            old.h.sum=crc(old.e,sizeof old.e);
            struct header expected=mirror(old.h);
            require(old.e[1].end<=last-33 && old.e[1].end>=end &&
                    !memcmp(old.e,tail.e,sizeof old.e) && !memcmp(&expected,&tail.h,512));
        }
    }
    printf("%llu %llu %llu %llu %llu %llu %d\n",(unsigned long long)(last+1),
           (unsigned long long)p.h.peer,(unsigned long long)(current/512),
           (unsigned long long)(target+1-start),(unsigned long long)offset,
           (unsigned long long)blocks,change);
    if(!apply || !change) return 0;
#ifdef FIXTURE
    require(!apply);
#endif
    int save=open("/tmp/pve-efi/boot/gpt.before",O_CREAT|O_TRUNC|O_RDWR|O_NOFOLLOW,0600);
    require(save>=0 && write(save,&p,sizeof p)==sizeof p && write(save,&s,sizeof s)==sizeof s &&
            !fsync(save));
    struct primary saved;
    struct secondary saved_tail;
    read_at(save,&saved,sizeof saved,0);
    read_at(save,&saved_tail,sizeof saved_tail,sizeof saved);
    require(!memcmp(&saved,&p,sizeof p) && !memcmp(&saved_tail,&s,sizeof s) && !close(save));
    sync();
    u32 pmbr=last;
    memcpy(p.mbr+458,&pmbr,4);
    p.e[1].end=target;
    p.h.peer=last; p.h.last=last-33;
    p.h.sum=crc(p.e,sizeof p.e); seal(&p.h);
    s.h=mirror(p.h);
    memcpy(s.e,p.e,sizeof s.e);
    write_at(fd,&s,sizeof s,(last-32)*512);
    write_at(fd,p.e,sizeof p.e,1024);
    write_at(fd,&p.h,512,512);
    write_at(fd,p.mbr,512,0);
    read_at(fd,&p,sizeof p,0);
    validate(&p,&s,fd,last);
    if(target!=end) {
        struct blkpg_partition b={.pno=2,.start=start*512,.length=(target+1-start)*512};
        struct blkpg_ioctl_arg a={.op=BLKPG_RESIZE_PARTITION,.datalen=sizeof b,.data=&b};
        require(!ioctl(fd,BLKPG,&a) && capacity(root)==(u64)b.length);
    }
    return 0;
}
