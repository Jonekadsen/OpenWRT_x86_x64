// Read one decompressed candidate sequentially. No target disk is opened.
static u32 little(const byte *p,int width) {
    u32 n=0;
    memcpy(&n,p,width);
    return n;
}
static void consume(void *p,size_t n) {
    require(fread(p,1,n,stdin)==n);
}
static void skip_image(u64 n) {
    static byte buf[131072];
    while(n) {
        size_t take=n<sizeof buf?n:sizeof buf;
        consume(buf,take);
        n-=take;
    }
}
static int candidate(void) {
    struct primary p;
    struct secondary s;
    const u64 root=1049088, end=root+2097152-1, last=end+63;
    consume(&p,sizeof p);
    require(p.h.peer==last && p.e[0].start==512 && p.e[0].end==root-1 &&
            p.e[1].start==root && p.e[1].end==end);
    skip_image(512*512-sizeof p);
    byte b[512];
    consume(b,512);
    u32 cluster=b[13],reserved=little(b+14,2),fat=little(b+22,2);
    u32 width=fat?2:4, dirs=(little(b+17,2)*32+511)/512;
    if(!fat) fat=little(b+36,4);
    require(little(b+11,2)==512 && b[16]==2 && reserved && fat && fat<=8192 &&
            cluster && cluster<=128 && !(cluster&(cluster-1)) && !little(b+19,2) &&
            (little(b+32,4)==1048576 || (width==4 && little(b+32,4)==1048572)) && little(b+510,2)==0xaa55);
    u32 count=(little(b+32,4)-reserved-fat*2-dirs)/cluster;
    require((width==4?count>=65525:count>=4085 && count<65525) &&
            (count+2)*width<=fat*512);
    skip_image((reserved-1)*512);
    byte *table=malloc(fat*512);
    require(table);
    consume(table,fat*512);
    for(u32 i=0;i<fat;i++) {
        consume(b,512);
        require(!memcmp(table+512*i,b,512));
    }
    u64 free_bytes=0;
    for(u32 i=2;i<count+2;i++)
        if(!little(table+width*i,width)) free_bytes+=cluster*512;
    free(table);
    const char marker[]="PVE43-TRANSFER-V1-FAT480";
    byte buf[65536+sizeof marker]={0};
    int protocol=0;
    for(u64 n=(1048576-reserved-fat*2)*512;n;) {
        size_t take=n<65536?n:65536;
        consume(buf+sizeof marker,take);
        if(!protocol && memmem(buf,take+sizeof marker,marker,sizeof marker-1)) protocol=1;
        memmove(buf,buf+take,sizeof marker);
        n-=take;
    }
    require(protocol && free_bytes>=480ULL*1048576);
    consume(b,512);
    require(!memcmp(b,"hsqs",4));
    skip_image((last-32-root-1)*512);
    consume(&s,sizeof s);
    require(getchar()==EOF && !ferror(stdin));
    validate(&p,&s,-1,last);
    printf("%llu\n",(unsigned long long)free_bytes);
    return 0;
}

// Compare stage2's output before writing any backup or changing the GRUB menu.
// A per-partition write leaves a different MBR/GPT, so compare just both partitions.
static int readback(const char *disk,int partitions) {
    int fd=open(disk,O_RDONLY);
    require(fd>=0);
    static byte image[131072],actual[131072];
    u64 start=partitions?512*512:0;
    u64 end=partitions?3146240ULL*512:3146303ULL*512;
    skip_image(start);
    for(u64 pos=start;pos<end;) {
        size_t n=end-pos<sizeof image?end-pos:sizeof image;
        consume(image,n);
        read_at(fd,actual,n,pos);
        require(!memcmp(image,actual,n));
        pos+=n;
    }
    if(partitions) skip_image(63*512);
    require(getchar()==EOF && !ferror(stdin));
    close(fd);
    return 0;
}
