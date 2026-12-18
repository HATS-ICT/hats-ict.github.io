"""Decode both final streams, check fast start, scan links and sample the cut."""
import io
import re
import subprocess

import zxingcpp
from PIL import Image

from render import END, FF, FPS, LINKS, MEDIA, OUT, WORK
from story import BEATS, CHAPTERS, OUTRO


def extract(path, t):
    cmd=[FF,'-loglevel','error','-ss',str(t),'-i',str(path),'-frames:v','1',
         '-f','image2pipe','-vcodec','png','pipe:1']
    return Image.open(io.BytesIO(subprocess.check_output(cmd))).convert('RGB')


def verify(square,site=False):
    tag='1x1' if square else '16x9'
    path=OUT / f'allocentric-shift_{tag}.mp4'
    if site:
        tag='website'
        path=MEDIA/'explainer.mp4'
    raw=path.read_bytes()
    w=1080 if square else 1920
    assert 0 < raw.index(b'moov') < raw.index(b'mdat')
    if site:
        assert len(raw)<25_000_000
    rate=len(raw)*8/END
    assert 192000<rate<30000000
    cmd=[FF,'-xerror','-nostats','-hide_banner','-i',str(path),
         '-af','ebur128=peak=true:framelog=verbose','-vf','freezedetect=n=-78dB:d=3',
         '-f','null','-']
    report=subprocess.run(cmd,stderr=subprocess.PIPE,check=True).stderr.decode()
    (WORK/f'{tag}-stream.txt').write_text(report,encoding='utf8')
    print(tag,f'{len(raw)/1e6:.2f} MB, {rate/1e6:.2f} Mbps',flush=True)
    for s in report.splitlines():
        if 'Stream #' in s or 'freeze_start' in s or 'Peak:' in s or 'LUFS' in s:
            print(s.strip())
    assert re.search(rf'Video: h264 \(High\).*yuv420p.*{w}x1080.*30 fps',report)
    assert 'Audio: aac (LC)' in report and '48000 Hz, stereo' in report
    assert re.search(rf'frame=\s*{int(END*FPS)}\b',report)
    # Restrict long holds to the ending, where all three links should stay still.
    starts=[float(t) for t in re.findall(r'freeze_start: ([\d.]+)',report)]
    stops=[float(t) for t in re.findall(r'freeze_end: ([\d.]+)',report)]
    for start,stop in zip(starts,stops+[END]):
        assert start>=OUTRO or stop-start<=3.4, (start,stop)
    assert -17<float(re.search(r'I:\s+(-?[\d.]+) LUFS',report)[1])<-15
    assert float(re.search(r'Peak:\s+(-?[\d.]+) dBFS',report)[1]) < -1
    expected={url for _,url,_ in LINKS}
    for t in [OUTRO+2,END-.1]:
        frame=extract(path,t)
        for width in [w,720,540]:
            reduced=frame.resize((width,round(1080*width/w)),Image.Resampling.LANCZOS)
            urls={r.text for r in zxingcpp.read_barcodes(reduced)}
            print(t,width,len(urls),'QR codes')
            assert urls==expected
    # A sample from each beat plus a denser look at the cuts and caption changes.
    for name,samples in [('film',[0]+[b-.96 for b in BEATS[1:]]+[END-2]),
                         ('motion',sorted([t+.25 for t,_ in CHAPTERS]+[
                                    8.43,18.5,19.35,22,30.2,34.5,51,70.8,75.41,82,86.5,90.3,
                                    93,94.5,96.5,99.25,108.45,115.71,128.16,136.9,146.71,169.3,
                                    175.32,182.44,191.3,195.98,203.62,205.5]))]:
        if site and name=='motion':
            continue
        thumb=(315,315) if square else (432,243)
        count=5 if square else 4
        sheet=Image.new('RGB',((thumb[0]+3)*count, (thumb[1]+3)*((len(samples)+count-1)//count)), '#233656')
        for i,t in enumerate(samples):
            still=extract(path,t)
            sheet.paste(still.resize(thumb,Image.Resampling.LANCZOS),
                        (i%count*(thumb[0]+3), i//count*(thumb[1]+3)))
        sheet.save(WORK/f'encoded-{tag}-{name}.png')


if __name__=='__main__':
    import sys
    for tag in sys.argv[1:] or ['wide','square','website']:
        assert tag in ('wide','square','website')
        verify(tag=='square',tag=='website')
