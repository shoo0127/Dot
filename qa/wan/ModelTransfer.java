package com.dotlab.studio;

import java.io.*;
import java.net.*;
import java.security.*;
import java.util.Locale;
import java.util.function.BooleanSupplier;
import javax.net.ssl.HttpsURLConnection;

/** User-selected model assets only. All URLs, sizes and digests come from the bundled catalog. */
final class ModelTransfer {
    interface Progress {void update(long done,boolean validating);}
    static final class Invalid extends IOException {Invalid(String reason){super(reason);}}
    static void check(BooleanSupplier stop)throws InterruptedIOException {
        if(stop.getAsBoolean()||Thread.currentThread().isInterrupted())throw new InterruptedIOException("일시 정지");
    }
    static boolean allowed(URL url) {
        String h=url.getHost().toLowerCase(Locale.ROOT);
        return url.getProtocol().equals("https")&&url.getUserInfo()==null&&(url.getPort()==-1||url.getPort()==443)
            &&(h.equals("huggingface.co")||h.endsWith(".huggingface.co")||h.equals("hf.co")||h.endsWith(".hf.co"));
    }
    static boolean canAppend(long offset,long expected,int code,String range)throws Invalid{
        if(code==200)return false;
        if(code==206&&("bytes "+offset+"-"+(expected-1)+"/"+expected).equals(range))return true;
        throw new Invalid("서버에서 올바른 파일 구간을 보내지 않았어요.");
    }
    static void download(String url, File part,long size,String sha,BooleanSupplier stop,Progress progress)throws IOException{
        if(size<1||size>(12L<<30)||!sha.matches("[0-9a-f]{64}"))throw new Invalid("다운로드 정보 오류");
        if(part.length()>size&&!part.delete())throw new Invalid("임시 파일을 지울 수 없어요.");
        long offset=part.length();
        check(stop);
        if(part.getAbsoluteFile().getParentFile().getUsableSpace()<size-offset+(96L<<20))throw new Invalid("기기 저장 공간이 부족해요.");
        if(offset<size){
            URL endpoint=new URL(url);
            for(int i=0;;i++){
                if(i>8||!allowed(endpoint))throw new Invalid("허용되지 않은 다운로드 경로예요.");
                HttpsURLConnection conn=(HttpsURLConnection)endpoint.openConnection();
                try{
                    check(stop);conn.setConnectTimeout(15000);conn.setReadTimeout(25000);
                    conn.setUseCaches(false);conn.setInstanceFollowRedirects(false);
                    conn.setRequestProperty("User-Agent","DotLab/1.1.1");
                    conn.setRequestProperty("Accept-Encoding","identity");
                    if(offset>0)conn.setRequestProperty("Range","bytes="+offset+"-");
                    int code=conn.getResponseCode();
                    if(code==301||code==302||code==303||code==307||code==308){
                        String next=conn.getHeaderField("Location");
                        if(next==null)throw new Invalid("모델 주소가 변경됐어요.");
                        endpoint=new URL(endpoint,next);continue;
                    }
                    if(code==408||code==429||code>=500)throw new IOException("HTTP "+code);
                    if(code!=200&&code!=206)throw new Invalid("모델 파일을 받을 수 없어요 (HTTP "+code+").");
                    boolean append=canAppend(offset,size,code,conn.getHeaderField("Content-Range"));
                    long remaining=size-(append?offset:0),declared=conn.getContentLengthLong();
                    if(declared>=0&&declared!=remaining)throw new Invalid("배포 파일 크기가 달라요.");
                    try(InputStream in=conn.getInputStream()){copy(in,part,append,size,stop,progress);}
                    break;
                } finally {conn.disconnect();}
            }
        }
        verify(part,size,sha,stop,progress);
    }
    static void copy(InputStream in, File part,boolean append,long size,BooleanSupplier stop,Progress progress)throws IOException{
        long n=append?part.length():0;
        byte[] buffer=new byte[256*1024];
        try(FileOutputStream out=new FileOutputStream(part,append)){
            int read;
            while((read=in.read(buffer))!=-1){
                check(stop);
                if(n+read>size)throw new Invalid("다운로드 크기 초과");
                out.write(buffer,0,read);n+=read;progress.update(n,false);
            }
            out.getFD().sync();
        }
        if(n!=size)throw new EOFException("전송이 중단됐어요.");
    }
    static void verify(File f,long size,String sha,BooleanSupplier stop,Progress progress)throws IOException{
        check(stop);MessageDigest md;
        try{md=MessageDigest.getInstance("SHA-256");}catch(NoSuchAlgorithmException ex){throw new AssertionError(ex);}
        byte[] b=new byte[512*1024];long n=0;
        try(InputStream in=new FileInputStream(f)){
            int r;
            while((r=in.read(b))!=-1){check(stop);md.update(b,0,r);n+=r;progress.update(n,true);}
        }
        StringBuilder digest=new StringBuilder();
        for(byte v:md.digest())digest.append(Integer.toHexString((v&255)+256).substring(1));
        if(n!=size||!sha.contentEquals(digest)){
            f.delete();throw new Invalid("파일 검증 실패 · 다시 받아 주세요.");
        }
    }
}
