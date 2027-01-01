package com.dotlab.studio;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

public class ClipEngine {
    public interface Step {void onStep(int current,int total);}
    static native int[][] generateCpu(byte[] m,byte[] t,byte[] vae,byte[] prompt,int[] source,int[][] controls,int side,int frames,int steps,long seed,Step callback);
    static byte[] utf(String s){return s.getBytes(StandardCharsets.UTF_8);}
    public static void main(String[] args)throws Exception {
        List<String> entries=Files.readAllLines(Paths.get("qa/wan/files.tsv"));
        byte[][] models=new byte[3][];
        for(int i=0;i<3;i++){
            String[] fields=entries.get(i).split("\\t");
            File model=new File("model-"+i+(i==2?".safetensors":".gguf"));
            if(args[0].equals("fetch")){
                int retries=0;
                for(;;){
                    try{
                        ModelTransfer.download(fields[0],model,Long.parseLong(fields[1]),fields[2],()->false,(n,v)->{});
                        break;
                    }catch(IOException e){
                        System.out.println("Transfer error "+e.getClass().getSimpleName());
                        if(++retries>=3)throw e;Thread.sleep(4000);
                    }
                }
                System.out.println("Verified "+model+" · "+model.length());
            }
            models[i]=utf(model.getAbsolutePath());
        }
        if(args[0].equals("fetch"))return;
        System.load(Paths.get("build/libdot_film.so").toAbsolutePath().toString());
        String prompt="A small orange sailing boat glides slowly across a calm blue alpine lake, water ripples, pine trees, sunlit snowy mountains in the distance, wide landscape shot, steady camera";
        int[][] video=generateCpu(models[0],models[1],models[2],utf(prompt),null,null,256,9,8,5678,(n,m)->System.out.println("Denoising "+n+"/"+m));
        if(video==null||video.length!=9)throw new IOException("Expected 9 frames");
        long diff=0;
        try(DataOutputStream out=new DataOutputStream(new BufferedOutputStream(new FileOutputStream("wan.rgb")))){
            for(int i=0;i<video.length;i++){
                if(video[i].length!=65536)throw new IOException("dimensions");
                for(int j=0;j<65536;j++){
                    int v=video[i][j];out.writeByte(v>>16);out.writeByte(v>>8);out.writeByte(v);
                    if(i>0)diff+=Math.abs((v&255)-(video[i-1][j]&255));
                }
            }
        }
        if(diff==0)throw new IOException("Frozen output");
        System.out.println("Inference completed. 9 frames, channel difference "+diff);
    }
}
