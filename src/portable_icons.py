"""Bounded PNG-in-ICO decoding for Tk on macOS, with no imaging dependency."""
import struct


def ico_png(data,size=20):
    if not 6<=len(data)<=4*1024*1024 or data[:4]!=b'\x00\x00\x01\x00':raise ValueError('无效的 ICO 文件')
    count=struct.unpack_from('<H',data,4)[0]
    if not 1<=count<=256 or len(data)<6+16*count:raise ValueError('ICO 条目无效')
    choices=[]
    for index in range(count):
        w,h,_,_,_,_,length,offset=struct.unpack_from('<4B2H2I',data,6+16*index)
        if offset<6+16*count or offset+length>len(data):continue
        payload=data[offset:offset+length]
        if payload[:8]!=b'\x89PNG\r\n\x1a\n' or len(payload)<24 or payload[12:16]!=b'IHDR':continue
        width,height=struct.unpack_from('>II',payload,16)
        if not 1<=width<=256 or width!=height or width!=(w or 256) or height!=(h or 256):continue
        choices.append((width<size,abs(width-size),width,payload))
    if not choices:raise ValueError('此旧式 ICO 没有 PNG 图层；请选择 Lucide 或新版 ICO')
    return min(choices,key=lambda item:item[:3])[3]
