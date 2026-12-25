// Only image processing is linked into this test program. No disk APIs.
using System;
using System.IO;
using System.Linq;
using System.Text;
using static Hybrid;

class WriterTest
{
    static void Reject(Action test) {
        try { test(); }
        catch (InvalidDataException) { return; }
        throw new Exception("Invalid input accepted.");
    }

    static byte[] Sample()
    {
        byte[] image = new byte[4097*512];
        image[510]=85; image[511]=170; image[446]=128;
        var start = new uint[]{128,72,2048,3072};
        var size = new uint[]{1920,56,1024,1025};
        Encoding.ASCII.GetBytes("\u0001CD001\u0001").CopyTo(image,32768);
        Encoding.ASCII.GetBytes("ARIDREC".PadRight(32)).CopyTo(image,32808);
        for (int i=0; i<4; i++) {
            image[450+i*16]=new byte[]{0x83,0xef,0x0c,0x0c}[i];
            BitConverter.GetBytes(start[i]).CopyTo(image,454+i*16);
            BitConverter.GetBytes(size[i]).CopyTo(image,458+i*16);
            if (i<2) continue;
            int at=(int)start[i]*512;
            Encoding.ASCII.GetBytes((i==2?"ARIDTOOLS":"ARIDLOG").PadRight(11)+"FAT32   ").CopyTo(image,at+71);
            BitConverter.GetBytes(size[i]).CopyTo(image,at+32);
            image[at+12]=2; image[at+510]=85; image[at+511]=170;
        }
        image[image.Length-1]=91;
        return image;
    }

    static void Main(string[] args)
    {
        foreach (uint sector in new uint[]{512, 4096, 8192, 65536}) {
            foreach(long address in new long[]{0x100000000,0x100000001,0x10000ffff}) {
                long aligned = AlignedAddress(address, sector);
                Require(aligned % sector == 0 && aligned >= address && aligned < address + sector,
                        "Unbuffered write outside the allocated block.");
            }
        }
        foreach (uint invalid in new uint[]{0,256,1023,65537,Block*2})
            Reject(()=>AlignedAddress(1,invalid));
        byte[] src = Sample();
        var input = new MemoryStream(src);
        var target = new MemoryStream();
        string sha=Validate(input,null,p=>{});
        Reject(()=>Validate(input,new string('0',64),p=>{}));
        foreach (int i in new[]{510,450,32769,2048*512+71,3072*512+71,458+3*16}) {
            src[i]^=1;
            Reject(()=>Inspect(input));
            src[i]^=1;
        }
        Action<long,bool> copy=(capacity,corrupt)=>Copy(input,capacity,
            (b,n)=>target.Write(b,0,n),()=>{
                if (corrupt) target.GetBuffer()[input.Length-1]^=1;
                target.Position=0;
            },(b,n)=>target.Read(b,0,n),sha,(label,p)=>{});
        Reject(()=>copy(input.Length-512,false));
        Require(target.Length==0,"Short target modified");
        copy(input.Length,false);
        Require(src.SequenceEqual(target.ToArray()),"Copy differs");
        Require(target.Position==input.Length,"Final sector omitted from readback");
        target.Position=0;
        Reject(()=>copy(input.Length,true));
        target.Position=0;
        Reject(()=>Copy(input,input.Length,(b,n)=>target.Write(b,0,n),()=>target.Position=0,
            (b,n)=>target.Read(b,0,n==512 ? n-1 : n),sha,(label,p)=>{}));
        Console.WriteLine("Passed synthetic hybrid layout, checksum, capacity, complete copy and corrupted readback.");
        foreach (var path in args) using (var stream=File.OpenRead(path)) {
            string side=Sidecar(path);
            Require(side!=null,"Missing sidecar.");
            Console.WriteLine("Image digest verified: "+Validate(stream,side,p=>{}));
        }
    }
}
