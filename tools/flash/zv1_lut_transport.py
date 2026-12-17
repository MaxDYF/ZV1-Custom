"""Bounded FileControl reads for the LUT installation and WBI backup.

Uses the same Sony framing as the existing local zvcolor acquisition transport,
with an explicit 60 MiB limit for the verified WBI partition.
"""
import struct
import time
import re
from zv1_storage import Profile, RAW

HEADER=struct.Struct('<IHHBBBB')


def read_file(device,path,sink,expected,seconds=180,progress=None,*,profile=None):
    if path in RAW[:3] and not isinstance(profile,Profile):
        raise ValueError('Verified storage profile required for user/boot read')
    sizes=(profile or Profile.ORIGINAL).sizes
    if path in sizes:
        if expected!=sizes[path]:raise ValueError('Unexpected block-device capacity')
    elif not (path.startswith('/setting/zvc/') or path.startswith('/tmp_network/zv1lut-install/') or
              path in ('/etc/ld.so.preload','/etc/ld.so.preload.zv1lut.new') or
              re.fullmatch(r'/etc/\.zvc-[0-9a-f]{8}(?:\.old)?',path)):
        raise ValueError('Path outside LUT installation scope')
    bound=sizes.get(path,60*1024*1024)
    if not 0<=expected<=bound:raise ValueError('Read size exceeds bound')
    name=path.encode('ascii');name+=b'\0'*(4-len(name)%4)
    request=struct.pack('<HH',2,len(name))+name
    sequence=device._sequence;driver=device.driver;deadline=time.monotonic()+seconds
    if driver.getId()!=(0x054c,0x0336):raise ValueError('Requires Sony service channel')
    driver.write(HEADER.pack(len(request),0xff01,sequence,0,0,0,0)+request)
    def receive(n,delimiter=False):
        remaining=deadline-time.monotonic()
        if remaining<=0:raise TimeoutError('File read deadline exceeded')
        data=driver.read(n,timeout=max(1,min(5000,int(remaining*1000))))
        if not isinstance(data,bytes) or len(data)>n or (not data and not delimiter):
            raise RuntimeError('Invalid USB response length')
        return data
    def exact(n):
        value=bytearray()
        while len(value)<n:value.extend(receive(n-len(value)))
        return bytes(value)
    count=0
    while True:
        size,pfunc,seq,version,micon,offset,response=HEADER.unpack(exact(HEADER.size))
        if seq!=sequence or size!=expected-count:raise RuntimeError('Response sequence/remaining size mismatch')
        payload=min(size,0x100000);done=0
        while done<payload:
            length=min(payload-done,0x8000);body=exact(length)
            if sink.write(body)!=len(body):raise RuntimeError('Short host write')
            count+=len(body);done+=len(body)
            if length%512==0:receive(512,True)
            if progress:progress(count,expected)
        if size<=0x100000:break
    if count!=expected or response!=1:raise RuntimeError('Incomplete/rejected file read')
    device._sequence+=1
    return count
