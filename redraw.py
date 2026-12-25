"""Rerender fixed signs only, retaining every index, label and user override."""
from freeze import T, ORDER, json, renderer

def redraw():
    with renderer() as render:
        for i,row in enumerate(json.loads(ORDER.read_bytes())):
            render(row,T/f'ldy_{i}.png')
        for k,row in [('nanshuncheng',['南顺城路','NANSHUNCHENG LU','e']),('qingniannan',['青年南大街','QINGNIANNAN DAJIE','n'])]:
            render(row,T/(k+'.png'))

if __name__=='__main__':
    redraw()
