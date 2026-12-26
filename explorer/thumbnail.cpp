// Use the Windows Shell thumbnail provider, isolated from the Qt process.
#include <windows.h>
#include <shobjidl.h>
#include <cstdio>
#include <vector>
#include <io.h>
#include <fcntl.h>
#include <shellapi.h>

// Shell providers may return placeholders. Read the icon without launching the file.
static HBITMAP executable_icon(const wchar_t *path, int size) {
    HICON icon = nullptr;
    if (size>256) size=256;
    if (PrivateExtractIconsW(path,0,size,size,&icon,nullptr,1,0)!=1 || !icon) {
        if (!ExtractIconExW(path,0,&icon,nullptr,1) || !icon) return nullptr;
    }
    HDC screen=GetDC(nullptr), dc=CreateCompatibleDC(screen);
    HBITMAP result=CreateCompatibleBitmap(screen,size,size);
    HGDIOBJ old=SelectObject(dc,result);
    RECT rect={0,0,size,size};
    HBRUSH bg=CreateSolidBrush(RGB(9,44,26));
    FillRect(dc,&rect,bg);
    DrawIconEx(dc,0,0,icon,size,size,0,nullptr,DI_NORMAL);
    SelectObject(dc,old);
    DeleteObject(bg);
    DeleteDC(dc);
    ReleaseDC(nullptr,screen);
    DestroyIcon(icon);
    return result;
}

int wmain(int argc, wchar_t **argv) {
    if (argc != 3 || FAILED(CoInitializeEx(nullptr,COINIT_APARTMENTTHREADED))) return 1;
    int size=_wtoi(argv[2]);
    if (size<1 || size>2048) return 2;
    HBITMAP image=nullptr;
    auto ext=wcsrchr(argv[1],L'.');
    if (ext && (!_wcsicmp(ext,L".exe") || !_wcsicmp(ext,L".dll")))
        image=executable_icon(argv[1],size);
    if (!image) {
        IShellItemImageFactory *factory=nullptr;
        if (FAILED(SHCreateItemFromParsingName(argv[1],nullptr,IID_PPV_ARGS(&factory)))) return 3;
        HRESULT result=factory->GetImage({size,size},static_cast<SIIGBF>(SIIGBF_BIGGERSIZEOK | SIIGBF_THUMBNAILONLY),&image);
        factory->Release();
        if (FAILED(result)) return 3;
    }
    BITMAP bm{};
    if (!GetObject(image,sizeof(bm),&bm) || bm.bmWidth<2 || bm.bmHeight<2 ||
        bm.bmWidth>4096 || bm.bmHeight>4096) return 4;
    BITMAPINFO info{};
    info.bmiHeader={sizeof(BITMAPINFOHEADER),bm.bmWidth,bm.bmHeight,1,32,BI_RGB};
    DWORD len=4*bm.bmWidth*bm.bmHeight;
    std::vector<BYTE> pixels(len);
    HDC dc=GetDC(nullptr);
    int read=GetDIBits(dc,image,0,bm.bmHeight,pixels.data(),&info,DIB_RGB_COLORS);
    ReleaseDC(nullptr,dc);
    DeleteObject(image);
    CoUninitialize();
    if (read!=bm.bmHeight) return 5;
    DWORD offset=sizeof(BITMAPFILEHEADER)+sizeof(BITMAPINFOHEADER);
    BITMAPFILEHEADER header={0x4d42,offset+len,0,0,offset};
    _setmode(_fileno(stdout),_O_BINARY);
    fwrite(&header,sizeof(header),1,stdout);
    fwrite(&info.bmiHeader,sizeof(info.bmiHeader),1,stdout);
    fwrite(pixels.data(),1,len,stdout);
    return 0;
}
