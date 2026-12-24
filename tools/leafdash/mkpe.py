#!/usr/bin/env python3
"""mkpe.py - build a Windows CE 5 (SH-4) PE DLL/EXE from C sources with sh4-linux-gnu-gcc.

  mkpe.py -o out.dll [--exe] [--entry DllMain] src.c [src2.c ...]

Imports: reference `__imp_<Name>` (see ce.h IMPORT/CE macros); every such symbol becomes an
import by name from COREDLL.dll (or `__imp_<Dll>__<Name>` for another DLL, e.g.
__imp_OLE32__CoInitializeEx). Calls into Windows CE must go through ce_call() (cecall.S),
because the Microsoft SH ABI differs from gcc's (16-byte home area, stack args at sp+16).

The ELF is linked at a fixed base with relocations kept (-q); every R_SH_DIR32 becomes a
HIGHLOW base relocation, so the CE loader can move the image.
"""
import argparse, os, struct, subprocess, sys, tempfile
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection

GCC = 'sh4-linux-gnu-gcc'
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = 0x10000000
SALIGN = 0x1000
FALIGN = 0x200
CFLAGS = ['-O2', '-m4', '-ml', '-ffreestanding', '-fno-pic', '-fno-pie', '-nostdlib',
          '-fno-builtin', '-fno-stack-protector', '-fno-asynchronous-unwind-tables',
          '-fshort-wchar', '-Wall', '-I', HERE]

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit('FAILED: %s\n%s%s' % (' '.join(cmd), r.stdout, r.stderr))
    return r.stdout

def align(v, a):
    return (v + a - 1) & ~(a - 1)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('-o', required=True)
    ap.add_argument('--exe', action='store_true')
    ap.add_argument('--entry', default=None)
    ap.add_argument('--base', type=lambda v: int(v, 0), default=None,
                    help='image base (default 0x10000000; an XIP ROM module must be linked at its load VA, e.g. 0x10000)')
    ap.add_argument('--cflag', action='append', default=[], help='extra compiler flag (repeatable)')
    ap.add_argument('src', nargs='+')
    a = ap.parse_args()
    global BASE
    if a.base is not None:
        BASE = a.base
    entry = a.entry or ('WinMainCRTStartup' if a.exe else 'DllMain')
    tmp = tempfile.mkdtemp(prefix='mkpe')
    objs = []
    for s in a.src + [os.path.join(HERE, 'cecall.S')]:
        o = os.path.join(tmp, os.path.basename(s) + '.o')
        run([GCC] + CFLAGS + a.cflag + ['-c', s, '-o', o])
        objs.append(o)
    # imports
    und = set()
    for o in objs:
        for line in run(['sh4-linux-gnu-nm', '-u', o]).split():
            if line.startswith('__imp_'):
                und.add(line)
    imps = sorted(und)
    known = os.path.join(HERE, 'coredll-qy7-main.txt')
    if os.path.exists(known):
        names = set(open(known).read().split())
        bad = [s[6:] for s in imps if '__' not in s[6:] and s[6:] not in names]
        if bad:
            sys.exit('not exported by the QY7 coredll (the unit would refuse the DLL): ' + ', '.join(bad))
    imp_s = os.path.join(tmp, 'imp.S')
    with open(imp_s, 'w') as f:
        f.write('\t.section .iat,"aw"\n\t.align 2\n')
        groups = {}
        for s in imps:
            groups.setdefault(s[6:].split('__', 1)[0] if '__' in s[6:] else '', []).append(s)
        for g in sorted(groups):                     # COREDLL ('') first, then one run per DLL
            for s in groups[g]:
                f.write('\t.global %s\n%s:\t.long 0\n' % (s, s))
            f.write('\t.long 0\n')                  # zero slot ends each DLL's IAT run
    io = os.path.join(tmp, 'imp.o'); run([GCC] + CFLAGS + ['-c', imp_s, '-o', io]); objs.append(io)
    lds = os.path.join(tmp, 'pe.ld')
    with open(lds, 'w') as f:
        f.write('''ENTRY(%s)
SECTIONS {
  . = 0x%x;
  .text : { *(.text .text.*) *(.rodata .rodata.* .rodata1) }
  . = ALIGN(0x1000);
  .data : { *(.data .data.* .sdata) *(.bss .bss.* COMMON .sbss) }
  . = ALIGN(0x1000);
  .iat : { *(.iat) }
  /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame) }
}
''' % (entry, BASE + SALIGN))
    elf = os.path.join(tmp, 'out.elf')
    run([GCC] + CFLAGS + ['-Wl,-q', '-Wl,--no-relax', '-T', lds, '-o', elf] + objs +
        [run([GCC, '-print-libgcc-file-name']).strip()])
    build_pe(elf, a.o, imps, entry, a.exe)

def build_pe(elfpath, out, imps, entry, is_exe):
    ef = ELFFile(open(elfpath, 'rb'))
    secs = {}
    for name in ('.text', '.data', '.iat'):
        s = ef.get_section_by_name(name)
        if s is None or s['sh_size'] == 0:
            secs[name] = None
            continue
        data = s.data() if s['sh_type'] != 'SHT_NOBITS' else b''
        secs[name] = dict(va=s['sh_addr'], size=s['sh_size'], data=bytearray(data))
    # .data contains .bss: pad its raw data to full size (zero)
    if secs['.data']:
        d = secs['.data']; d['data'] += bytes(d['size'] - len(d['data']))
    # bss may be a separate NOBITS piece inside .data range: re-read whole range
    symtab = ef.get_section_by_name('.symtab')
    sym = {s.name: s['st_value'] for s in symtab.iter_symbols()}
    # relocations (R_SH_DIR32 = 1) in final image
    relocs = []
    for rs in ef.iter_sections():
        if not isinstance(rs, RelocationSection):
            continue
        tgt = ef.get_section(rs['sh_info'])
        if tgt.name not in ('.text', '.data'):
            continue
        for r in rs.iter_relocations():
            t = r['r_info_type']
            if t == 1:
                relocs.append(r['r_offset'])
            elif t in (0,):
                pass
            elif t in (2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13):
                pass  # pc-relative kinds, nothing to do
            else:
                pass
    # layout: text, data, iat+imports (.idata), reloc
    text = secs['.text']; data = secs['.data']; iat = secs['.iat']
    sections = []
    def add(name, va, raw, vsize, flags):
        sections.append(dict(name=name, rva=va - BASE, raw=bytes(raw), vsize=vsize, flags=flags))
    add('.text', text['va'], text['data'], text['size'], 0x60000020)
    if data:
        add('.data', data['va'], data['data'], data['size'], 0xC0000040)
    # .idata: IAT (already linked) + descriptors + ILT + names appended after
    idata_va = iat['va']
    by_dll = {}
    for s in imps:
        n = s[len('__imp_'):]
        if '__' in n:
            dll, fn = n.split('__', 1); dll += '.dll'
        else:
            dll, fn = 'COREDLL.dll', n
        by_dll.setdefault(dll, []).append((fn, sym[s]))
    blob = bytearray(iat['data'])
    off = align(len(blob), 4)
    blob += bytes(off - len(blob))
    desc_off = off
    ndesc = len(by_dll)
    blob += bytes(20 * (ndesc + 1))
    entries = []
    for dll, fns in by_dll.items():
        blob += bytes(-len(blob) % 4)                 # ILT must be dword aligned
        ilt_off = len(blob); blob += bytes(4 * (len(fns) + 1))
        name_off = len(blob); blob += dll.encode() + b'\0'
        if len(blob) % 2: blob += b'\0'
        hn = []
        for fn, slot in fns:
            hn_off = len(blob); blob += struct.pack('<H', 0) + fn.encode() + b'\0'
            if len(blob) % 2: blob += b'\0'
            hn.append((hn_off, slot))
        entries.append((ilt_off, name_off, hn))
    rva0 = idata_va - BASE
    for i, (ilt_off, name_off, hn) in enumerate(entries):
        first_slot = min(s for _, s in hn)
        # IAT slots of one dll must be contiguous and in the same order as the ILT
        hn.sort(key=lambda x: x[1])
        for k, (hn_off, slot) in enumerate(hn):
            struct.pack_into('<I', blob, ilt_off + 4 * k, rva0 + hn_off)
            struct.pack_into('<I', blob, slot - idata_va, rva0 + hn_off)  # IAT pre-filled = ILT
        struct.pack_into('<IIIII', blob, desc_off + 20 * i, rva0 + ilt_off, 0, 0,
                         rva0 + name_off, first_slot - BASE)
    # each dll's IAT run must be terminated by a zero slot: imp.S keeps symbols sorted and
    # contiguous; insert check
    allslots = sorted(sym[s] for s in imps)
    dll_of = {}
    for dll, fns in by_dll.items():
        for _, slot in fns: dll_of[slot] = dll
    for i in range(1, len(allslots)):
        if dll_of[allslots[i]] != dll_of[allslots[i - 1]] and allslots[i] - allslots[i - 1] < 8:
            sys.exit('imports of different DLLs are interleaved; name them so they sort together and add a separator')
    add('.idata', idata_va, blob, len(blob), 0xC0000040)
    idata_dir = (rva0 + desc_off, 20 * (ndesc + 1))
    iat_dir = (rva0, len(iat['data']))
    # base relocations
    pages = {}
    for va in sorted(set(relocs)):
        rva = va - BASE
        pages.setdefault(rva & ~0xFFF, []).append(rva & 0xFFF)
    rel = bytearray()
    for page, offs in sorted(pages.items()):
        ents = [(3 << 12) | o for o in offs]
        if len(ents) % 2: ents.append(0)
        rel += struct.pack('<II', page, 8 + 2 * len(ents)) + b''.join(struct.pack('<H', e) for e in ents)
    last = sections[-1]
    reloc_rva = align(last['rva'] + last['vsize'], SALIGN)
    if rel:
        sections.append(dict(name='.reloc', rva=reloc_rva, raw=bytes(rel), vsize=len(rel), flags=0x42000040))
    # headers
    nsec = len(sections)
    hdr_size = align(0x80 + 4 + 20 + 224 + 40 * nsec, FALIGN)
    fptr = hdr_size
    for s in sections:
        s['fptr'] = fptr; s['rawsize'] = align(len(s['raw']), FALIGN); fptr += s['rawsize']
    size_image = align(sections[-1]['rva'] + sections[-1]['vsize'], SALIGN)
    dos = bytearray(0x80); dos[0:2] = b'MZ'; struct.pack_into('<I', dos, 0x3C, 0x80)
    chars = 0x0102 | (0 if is_exe else 0x2000)  # EXECUTABLE|32BIT (+DLL)
    coff = struct.pack('<HHIIIHH', 0x01A6, nsec, 0, 0, 0, 224, chars)
    dirs = [(0, 0)] * 16
    dirs[1] = idata_dir
    dirs[12] = iat_dir
    if rel: dirs[5] = (reloc_rva, len(rel))
    text_s = sections[0]
    code_size = text_s['rawsize']
    idata_size = sum(s['rawsize'] for s in sections[1:])
    opt = struct.pack('<HBBIIIIIIIIIHHHHHHIIIIHHIIIIII',
                      0x10B, 6, 0, code_size, idata_size, 0,
                      sym[entry] - BASE, text_s['rva'], sections[1]['rva'] if nsec > 1 else 0,
                      BASE, SALIGN, FALIGN, 5, 0, 0, 0, 5, 0, 0,
                      size_image, hdr_size, 0, 9, 0x0400 if not is_exe else 0,
                      0x10000, 0x1000, 0x100000, 0x1000, 0, 16)
    opt += b''.join(struct.pack('<II', r, s) for r, s in dirs)
    sh = b''
    for s in sections:
        sh += struct.pack('<8sIIIIIIHHI', s['name'].encode(), s['vsize'], s['rva'], s['rawsize'],
                          s['fptr'], 0, 0, 0, 0, s['flags'])
    img = bytearray(dos + b'PE\0\0' + coff + opt + sh)
    img += bytes(hdr_size - len(img))
    for s in sections:
        img += s['raw'] + bytes(s['rawsize'] - len(s['raw']))
    open(out, 'wb').write(img)
    print('%s: %d bytes, entry %s @ rva 0x%x, %d imports, %d relocs' %
          (out, len(img), entry, sym[entry] - BASE, len(imps), len(relocs)))

if __name__ == '__main__':
    main()
