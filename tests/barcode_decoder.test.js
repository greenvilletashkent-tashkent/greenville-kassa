'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),z=require('../public/zxing.min.js');
const L=['0001101','0011001','0010011','0111101','0100011','0110001','0101111','0111011','0110111','0001011'];
const G=['0100111','0110011','0011011','0100001','0011101','0111001','0000101','0010001','0001001','0010111'];
const R=L.map(s=>s.replace(/[01]/g,c=>c==='0'?'1':'0'));
const parity=['LLLLLL','LLGLGG','LLGGLG','LLGGGL','LGLLGG','LGGLLG','LGGGLL','LGLGLG','LGLGGL','LGGLGL'];
function ean13(s){return '101'+[...s.slice(1,7)].map((d,i)=>(parity[+s[0]][i]==='L'?L:G)[+d]).join('')+'01010'+[...s.slice(7)].map(d=>R[+d]).join('')+'101'}
function ean8(s){return '101'+[...s.slice(0,4)].map(d=>L[+d]).join('')+'01010'+[...s.slice(4)].map(d=>R[+d]).join('')+'101'}
function code128(s){const chars=[...s].map(c=>c.charCodeAt(0)-32),sum=(104+chars.reduce((n,c,i)=>n+c*(i+1),0))%103;return [104,...chars,sum,106].map(n=>Array.from(z.Code128Reader.CODE_PATTERNS[n],(width,i)=>(i%2?'0':'1').repeat(width)).join('')).join('')}
function decode(bits,format){bits='0'.repeat(20)+bits+'0'.repeat(20);const scale=3,width=bits.length*scale,height=100,pixels=new Uint8ClampedArray(width*height);for(let y=0;y<height;y++)for(let x=0;x<width;x++)pixels[y*width+x]=bits[Math.floor(x/scale)]==='1'?0:255;const hints=new Map([[z.DecodeHintType.POSSIBLE_FORMATS,[z.BarcodeFormat[format]]]]);return new z.MultiFormatReader().decode(new z.BinaryBitmap(new z.HybridBinarizer(new z.RGBLuminanceSource(pixels,width,height))),hints).getText()}
for(const [format,value,bits] of [['EAN_13','5901234123457',ean13('5901234123457')],['EAN_8','96385074',ean8('96385074')],['UPC_A','036000291452',ean13('0036000291452')],['CODE_128','TEST-128',code128('TEST-128')]])test('offline barcode decoder: '+format,()=>assert.equal(decode(bits,format),value));
