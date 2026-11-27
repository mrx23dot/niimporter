import struct

def writeFile(file, content):
  assert isinstance(content, list)
  with open(file, 'w', encoding='utf-8', newline='') as f:
    f.write('\n'.join(content))

def readFile(file, utf=True):
  text = []
  enc = 'utf-8' if (utf is True) else 'ascii'
  with open(file, 'r', encoding=enc, errors='ignore') as fobj:
    text += fobj.read().splitlines()
  return text

def decompress(blob):
  '''
    bit of a late response but these blocks are PKWARE DCL compressed. The two byte 0x0106 header specifies that the data is ASCII optimised (0x1) and to use a 4K dictionary (0x6).
    info https://www.reddit.com/r/compression/comments/o56whk/help_decompressing_a_proprietary_format/
  '''
  return _blast(blob[len(_HDR)+16:] if blob.startswith(_HDR) else blob)

# blob = header + <4I: rawSize, 0, rawSize, dclSize> + DCL stream
_HDR = b'CompressedElectronicsWorkbenchXML'

def compress(data):
  '''literal-only PKWARE DCL stream (valid, not size-reducing) with EWB blob header'''
  out, acc, n = bytearray(b'\x00\x06'), 0, 0
  def put(v, k):
    nonlocal acc, n
    acc |= v << n; n += k
    while n >= 8:
      out.append(acc & 255); acc >>= 8; n -= 8
  for b in data:
    put(b << 1, 9)  # flag 0 + raw byte
  put(1, 1)  # length/distance flag
  (ln, code), = [k for k, s in _LENCODE.items() if s == 15]
  for i in range(ln - 1, -1, -1):  # MSB first, bit-inverted
    put(((code >> i) & 1) ^ 1, 1)
  put(255, 8)  # 264 + 255 = 519 -> end of stream
  if n: out.append(acc)
  return _HDR + struct.pack('<4I', len(data), 0, len(data), len(out)) + bytes(out)

# --- PKWARE DCL "implode" decompressor (port of Mark Adler's blast.c) ---
_LITLEN = [11,124,8,7,28,7,188,13,76,4,10,8,12,10,12,10,8,23,8,9,7,6,7,8,7,6,55,8,23,24,12,11,
  7,9,11,12,6,7,22,5,7,24,6,11,9,6,7,22,7,11,38,7,9,8,25,11,8,11,9,12,8,12,5,38,5,38,5,11,7,5,6,
  21,6,10,53,8,7,24,10,27,44,253,253,253,252,252,252,13,12,45,12,45,12,61,12,45,44,173]
_LENLEN  = [2,35,36,53,38,23]
_DISTLEN = [2,20,53,230,247,151,248]
_BASE  = [3,2,4,5,6,7,8,9,10,12,16,24,40,72,136,264]
_EXTRA = [0,0,0,0,0,0,0,0,1,2,3,4,5,6,7,8]

def _huff(rep):
  lengths = []
  for b in rep:
    lengths += [b & 15] * ((b >> 4) + 1)
  # canonical code -> {(len, code): symbol}
  table, code = {}, 0
  for ln in range(1, 14):
    for sym, l in enumerate(lengths):
      if l == ln:
        table[(ln, code)] = sym
        code += 1
    code <<= 1
  return table

_LITCODE, _LENCODE, _DISTCODE = _huff(_LITLEN), _huff(_LENLEN), _huff(_DISTLEN)

def _blast(data):
  pos, bitbuf, bitcnt = 0, 0, 0
  def bits(n):
    nonlocal pos, bitbuf, bitcnt
    while bitcnt < n:
      bitbuf |= data[pos] << bitcnt; pos += 1; bitcnt += 8
    v = bitbuf & ((1 << n) - 1)
    bitbuf >>= n; bitcnt -= n
    return v
  def decode(table):
    code = ln = 0
    while True:
      code |= bits(1) ^ 1  # DCL stores codes bit-inverted
      ln += 1
      s = table.get((ln, code))
      if s is not None:
        return s
      if ln > 13:
        raise ValueError('bad huffman code')
      code <<= 1
  lit, dictbits = bits(8), bits(8)
  if lit > 1 or not 4 <= dictbits <= 6:
    raise ValueError('not a PKWARE DCL stream')
  out = bytearray()
  while True:
    if bits(1):
      sym = decode(_LENCODE)
      length = _BASE[sym] + bits(_EXTRA[sym])
      if length == 519:
        break  # end of stream
      sh = 2 if length == 2 else dictbits
      dist = (decode(_DISTCODE) << sh) + bits(sh) + 1
      for _ in range(length):
        out.append(out[-dist])
    else:
      out.append(decode(_LITCODE) if lit else bits(8))
  return bytes(out)

# selft tests
assert decompress(compress(b'<x>hello hello</x>' * 50)) == b'<x>hello hello</x>' * 50
