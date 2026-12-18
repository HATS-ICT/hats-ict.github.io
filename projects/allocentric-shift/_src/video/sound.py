"""Original score and foley. No recorded or game audio is mixed in."""
import math
import subprocess
import re
import wave

import imageio_ffmpeg
import numpy as np

from story import BEATS, END

RATE = 48000
P = 2 * math.pi
BEAT = .625  # 96 BPM
SCORE = np.zeros((int(RATE * END), 2), dtype=np.float32)
FX = np.zeros_like(SCORE)
RNG = np.random.default_rng(1729)


def clock(length):
    return np.arange(round(length * RATE)) / RATE


def mix(at, sound, level, pan=0, bus=SCORE):
    start = int(round(at * RATE))
    n = min(len(sound), len(bus) - start)
    if n <= 0:
        return
    signal = sound[:n] * level
    bus[start:start+n, 0] += signal * math.sqrt((1 - pan) / 2)
    bus[start:start+n, 1] += signal * math.sqrt((1 + pan) / 2)


def noise(t, centre, spread):
    f = np.fft.rfftfreq(len(t), 1/RATE)
    data = np.fft.rfft(RNG.standard_normal(len(t)))
    s = np.fft.irfft(data * np.exp(-.5*((f-centre)/spread)**2) * np.minimum(f/180, 1), len(t))
    return s / max(.001, s.std())


def pitch(key):
    return 440 * 2 ** ((key-69)/12)


def pluck(at, key, level=.12, pan=0, length=1.6, bus=SCORE):
    t = clock(length)
    f = P*pitch(key)*t
    d = t/length
    attack = 1-np.exp(-t*360)
    s = np.sin(f + .6*np.sin(f*2.001)*np.exp(-d*20)) + .19*np.sin(2.01*f)*np.exp(-9*d)
    s += .12*np.sin(f*3.994)*np.exp(-30*d) + .07*np.sin(f*5.04)*np.exp(-64*d)
    mix(at, s * attack * np.exp(-5.9*d) * (1-d), level, pan, bus)


def pad(at, chord, length, level):
    t = clock(length)
    env = np.minimum(1, t/.55)*np.minimum(1, (length-t)/1.3)
    for i, key in enumerate(chord):
        f = pitch(key)
        for side in [-1, 1]:
            a = P * (t*(f + side*.38) + .027*np.sin(P*(.21+.04*i)*t))
            s = np.sin(a) + .17*np.sin(2*a+.2) + .045*np.sin(3*a)
            mix(at, s*env**1.6, level*(1-i*.085), side*.68)


def bass(at, key, length, amp):
    t = clock(length)
    p = P*pitch(key)*t
    env = (1-np.exp(-55*t))*np.exp(-2*t/length)*np.minimum(1,(length-t)*15)
    mix(at, (np.sin(p)+.38*np.sin(p*2)+.11*np.sin(3*p))*env, amp)


def kick(at, amp):
    t = clock(.46)
    body = np.sin(P*(51*t+2.6*(1-np.exp(-47*t))))
    mix(at, body*(1-np.exp(-660*t))*np.exp(-13*t), amp)


def click(at, level=.06, pan=0, deep=False, bus=FX):
    t = clock(.125)
    a = 570 if deep else 1640
    tone = np.sin(P*t*a) + .3*np.sin(P*t*1.5*a)
    s = (noise(t, a*1.7, a*.83) * np.exp(-129*t) + tone * np.exp(-54*t))
    mix(at, s*(1-np.exp(-2400*t)), level, pan, bus)


def swoop(at, pan=0, amp=.06, length=.63):
    t = clock(length)
    x = t/length
    s = (noise(t, 460, 340) + .27*noise(t, 1560, 530)*x)*np.sin(np.pi*x)**3
    mix(at-length*.66, s*(1-x), amp, -pan, FX)
    mix(at-length*.63, s*x, amp, pan, FX)


def ping(at, key, pan, amp=.14):
    pluck(at, key, amp, pan, 1.06, FX)
    pluck(at+.155, key+12, amp*.17, -pan*.6, .57, FX)
    click(at, .037, pan)


def arrange():
    # An electric-piano ostinato alternates between the two sides of the stereo field.
    chords = [(38,[53,57,60,64]), (34,[53,57,60,62]), (41,[52,57,60,65]), (36,[52,55,62,64]),
              (38,[53,57,60,64]), (34,[53,57,62,65]), (33,[52,55,60,64]), (36,[52,55,58,62])]
    for bar in range(84):
        start = bar*BEAT*4
        root, c = chords[bar%8]
        if bar == 83:
            root,c = 41,[53,57,60,67]
        energy = .52 if bar < 4 or 28 <= bar <= 33 or 56 <= bar < 60 or bar >= 80 else .86
        if bar == 83:
            pad(start,c,4.3,.024)
            bass(start,root,3,.14)
            for i,n in enumerate(c):
                pluck(start+.14*i, n+12,.092, i*.24-.36,3)
            break
        pad(start,c,3.55,.019)
        bass(start+.06,root,1.64,.17*energy)
        if bar % 4 != 3:
            bass(start+2.5*BEAT,root+12,.78,.11*energy)
        riff = [(0,0),(1.5,2),(2,1),(3.5,3)] if bar%2==0 else [(0,1),(.75,2),(2.5,0)]
        if bar % 8 in (3,7) or 28 <= bar <= 33 or 65 <= bar <= 69:
            riff = [(0,1),(1,3)]
        for j,(unit, degree) in enumerate(riff):
            k = c[degree] + (12 if (bar%4==2 or j==1) else 0)
            at = start + unit*BEAT + (0 if j==0 else RNG.uniform(-.009,.009))
            pluck(at,k,.12*energy,(-1)**(bar+j)*.31,1.9)
            pluck(at+BEAT*.75,k,.024*energy,(-1)**(bar+j+1)*.54)
        if 4 <= bar < 80 and bar not in (9,10,11,13,22,28,29,30,31,32,33,34,51,54,65,66):
            for u in ([0,2.5] if bar%2==0 else [0,1.75]):
                kick(start+u*BEAT,.245*energy)
            for u in [1,3]:
                t = clock(.16)
                mix(start+u*BEAT,noise(t,1450,960)*np.exp(-34*t)*np.minimum(t*500,1),.041*energy,.15)
                click(start+u*BEAT,.057*energy,-.14,True,SCORE)
            for j in range(4):
                t = clock(.13)
                mix(start+(j+.52)*BEAT,noise(t,6550,1850)*np.exp(-47*t)*np.minimum(t*920,1),
                    energy*.014*(1+(j%2)*.5),.28*(-1)**j)
    # Panned cues follow each camera, the objective, probe targets and plotted data.
    for i,beat in enumerate(BEATS[:-1]):
        if beat in (48.75,53.75,63.75,78.75,125,130,178.75):
            continue
        swoop(beat+.16, .56*(-1)**i, .037 if 35 < beat < 142.5 else .054)
    ping(.06,69,-.42,.115)
    ping(.43,76,.42,.092)
    for i in range(3):
        click(4.12+i*.82,.095,.42*(i-1),True)
        ping(8.18+i*.19,[65,69,72][i],.51*(i-1),.09)
    for j in range(4):
        click(14.18+j*.37,.09,.55*(-1)**j,True)
    ping(19.08,72,0,.11)
    for at,pan in [(24.18,-.32),(29.27,.28),(34.33,.45),(39.41,0),(84.55,-.3),
                   (101.8,0),(185.5,.24),(200.65,0)]:
        click(at,.147,pan,True)
        click(at+.052,.086,pan)
        kick(at,.127)
    ping(30.51,69,.42,.115)
    ping(31.09,76,.44,.097)
    for j in range(5):
        click(38.95+j*.117,.073,-.67+j*.32)
    for j,note in enumerate([65,69,72]):
        ping(45.02+.29*j,note,.36,.12)
        ping(49.34+.42*j,[65,69,76][j],.45-j*.14,.126)
    for j in range(2):
        ping(54.53+j*.46,[72,65][j],.38,.125)
    for i in range(9):
        click(59.55+i/.96,.078,-.4+.09*i,True)
    for i,n in enumerate([65,69,72,76,72,69]):
        ping([69.22,70.98,74.09,75.72,78.51,79.92][i],n,.4*(-1)**i,.095)
    for j in range(6):
        click(85.09+j*.092,.044,(-1)**j*.36,True)
    for j,n in enumerate([65,69,72,76]):
        ping(88.39+j*.46,n,-.51+.33*j,.097)
        click(97.69+j*.56,.098,-.46+.31*j)
        for i in range(3):
            click(88.52+j*.48+i*.095,.043,-.34+.21*i)
    for j,n in enumerate([65,69,72]):
        ping(94.49+j*.37,n,(-.5,.15,.35)[j],.12)
    for j,x in enumerate([0,.25,.5,1]):
        ping(102.2+2.74*x,[65,69,72,77][j],x-.5,.103)
    for j in range(8):
        click(108.26+j*.27,.072,-.32+j*.115, j%4==0)
    ping(110.5,77,.18)
    for j in range(4):
        ping(114.83+j*.38,[72,69,67,64][j],.2,.098)
        ping([122.25,126.55,131.68,136.07][j],[65,69,72,67][j],.26,.112)
    ping(137.59,72,.26,.112)
    for j in range(3):
        ping(141.02+j*1.28,[65,69,72][j],.33,.094)
    for j in range(5):
        click(147.36+j*.48,.088,.31)
    for start in [151.25,157.5]:
        for j in range(9):
            click(start+.58+j*.441,.047,-.47+j*.135,j%2==0)
        ping(start+3.46,72,.26,.109)
    for i in range(2):
        click(168.81+i*.23,.108,.32*(-1)**i)
        for j in range(4):
            ping(174.15+4.9*i+j*.44,[72,69,67,65][j if not i else 3-j],(-.34 if not i else .34),.065)
    for at,n in [(164.92,65),(165.77,72),(190.95,65),(191.31,72),(196.11,76),(196.64,77),(201.15,72),(201.73,77)]:
        ping(at,n,.35,.112)
    swoop(204.55,.48,.043)
    for j,n in enumerate([65,69,72]):
        ping(204.86+j*.155,n,(j-1)*.43,.087)
    # A short, asymmetric room tail keeps the transients distinct on phone speakers.
    dry = SCORE+FX
    result = dry.copy()
    for n in range(18):
        delay = round(RATE*(.025+.043*n+RNG.uniform(-.011,.011)))
        result[delay:] += dry[:-delay,::-1 if n%2 else 1] * (.084 * .83**n)
    result[-RATE*2:] *= np.linspace(1,0,2*RATE)[:,None]
    return result


def master(file):
    data = arrange()
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    meter = subprocess.run([ff,'-hide_banner','-f','f32le','-ar',str(RATE),'-ac','2','-i','-',
        '-af','loudnorm=I=-16:TP=-1.8:print_format=json','-f','null','-'],
        input=data.tobytes(),stderr=subprocess.PIPE,check=True).stderr.decode()
    lufs = float(re.search(r'"input_i"\s*:\s*"([-\d.]+)"',meter)[1])
    gain = 10**((-15.9-lufs)/20)
    data *= gain
    high = abs(data) > .68
    data[high] = np.sign(data[high])*(.68+.13*np.tanh((abs(data[high])-.68)/.13))
    print(f"Mix gain {20*np.log10(gain):.1f} dB, peak {20*np.log10(abs(data).max()):.1f} dBFS")
    with wave.open(str(file),'wb') as output:
        output.setparams((2,2,RATE,0,'NONE',''))
        output.writeframes((data*32767).astype('<i2').tobytes())
