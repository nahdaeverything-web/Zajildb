/**
 * THE CERTIFICATE AS A FILE (RULED 2026-11-22 and 2026-11-27, J1–J6): a real PDF (A4) and a real image (9:16), made on
 * the device from the sheet the browser has already laid out — so Arabic is shaped by the browser itself, exactly as on
 * screen and on paper.
 *
 * Loaded ONLY when the certificate asks for a file: view.tsx imports this module dynamically, so it is its own chunk;
 * the service worker precaches every file of the build (scripts/build-sw.mjs walks out/), so it works offline (J2).
 *
 *   capture  modern-screenshot 4.7.0 (MIT, no dependencies) — chosen over html-to-image (its origin) because it is the
 *            maintained fork (4.7.0 of 2026-04 against html-to-image's last release of 2025-04) and it carries the fixes
 *            made since for web-font embedding and image loading; 13.9 KB gzip against 6.7 KB (measured from the
 *            packages). It clones the node into an SVG foreignObject with every computed style inlined, embeds the
 *            document's own @font-face files and the photos as data URLs, and draws that onto a canvas.
 *   PDF      one A4 landscape page holding the captured sheet as a JPEG — written below, no PDF library.
 */
import { domToCanvas } from 'modern-screenshot';

/** J1: the A4 sheet is drawn at this density (297 × 210 mm → 2339 × 1654 px). PROPOSED. */
export const PDF_DPI = 200;
/** J1: the 9:16 image is 1080 × 1920 px; the sheet is designed at 405 × 720 CSS px (certificate-v1 «÷ 2.667»). */
export const IMAGE_PX = [1080, 1920] as const;
/** J1: the JPEG's quality inside the PDF. PROPOSED. */
export const JPEG_QUALITY = 0.92;
const A4_PT = [841.89, 595.28] as const;   // 297 × 210 mm in PDF points

export type Why = 'image' | 'font' | 'canvas' | 'share' | 'other';
/** A failure that knows what to tell the fancier (J6). */
export class ExportError extends Error {
  why: Why;
  constructor(why: Why, message?: string) { super(message || why); this.why = why; }
}

// ───────────────────────────────────────────────── J4: nothing is captured before its fonts and photos are in
async function ready(sheet: HTMLElement) {
  if (document.fonts) {
    await document.fonts.ready;
    const family = getComputedStyle(sheet).fontFamily.split(',')[0].replace(/["']/g, '').trim();
    const faces: FontFace[] = []; document.fonts.forEach((f) => { if (f.family.replace(/["']/g, '') === family) faces.push(f); });
    if (faces.some((f) => f.status === 'error')) throw new ExportError('font', family);
  }
  await Promise.all([...sheet.querySelectorAll('img')].map(async (img) => {
    if (!img.complete) await new Promise<void>((res, rej) => { img.addEventListener('load', () => res(), { once: true }); img.addEventListener('error', () => rej(new ExportError('image', img.src)), { once: true }); });
    if (!img.naturalWidth) throw new ExportError('image', img.src);
    try { await img.decode(); } catch { throw new ExportError('image', img.src); }
  }));
}

/**
 * The sheet, drawn at `scale` CSS px → canvas px, at its own size (the preview's fit-to-screen transform and its hairline
 * outline are the screen's, not the sheet's). A photo the capture cannot embed is not silently drawn empty: it fails.
 */
async function draw(sheet: HTMLElement, scale: number): Promise<HTMLCanvasElement> {
  const missed: string[] = [];
  const canvas = await domToCanvas(sheet, {
    scale, width: sheet.offsetWidth, height: sheet.offsetHeight, backgroundColor: '#ffffff', timeout: 20000,
    style: { transform: 'none', outline: 'none', margin: '0', position: 'static', insetInlineStart: 'auto', top: 'auto' } as Partial<CSSStyleDeclaration>,
    fetch: { placeholderImage: (img: HTMLImageElement | SVGImageElement) => { missed.push(String((img as HTMLImageElement).src || '')); return ''; } },
  });
  if (missed.length) throw new ExportError('image', missed[0]);
  if (!canvas || !canvas.width || !canvas.height) throw new ExportError('canvas');
  return canvas;
}

/**
 * J4. Measured 2026-11-27, in a fresh page, with a photo on the sheet and the fonts waited for: the first capture and
 * the second are pixel-identical in Chromium AND in Playwright's WebKit (A4 and 9:16) — so where it was measured, a
 * second pass is not needed. It is still made on WebKit (Safari, every iOS browser), whose iOS build could not be
 * measured here and is where the first-pass misses are reported: one extra capture there. PROPOSED.
 */
export const CAPTURE_PASSES = () => (/AppleWebKit/.test(navigator.userAgent) && !/Chrome|Chromium|Edg\//.test(navigator.userAgent) ? 2 : 1);

export async function captureSheet(sheet: HTMLElement, scale: number): Promise<HTMLCanvasElement> {
  await ready(sheet);
  let canvas = await draw(sheet, scale);
  for (let i = 1; i < CAPTURE_PASSES(); i++) canvas = await draw(sheet, scale);
  return canvas;
}

const toBlob = (c: HTMLCanvasElement, type: string, q?: number) => new Promise<Blob>((res, rej) =>
  c.toBlob((b) => (b ? res(b) : rej(new ExportError('canvas'))), type, q));

/** J1: the 9:16 sheet as a 1080 × 1920 PNG. */
export async function sheetToPng(sheet: HTMLElement): Promise<Blob> {
  const canvas = await captureSheet(sheet, IMAGE_PX[0] / sheet.offsetWidth);
  return toBlob(canvas, 'image/png');
}

/** J1: the A4 sheet as a one-page A4 landscape PDF holding it as a JPEG at PDF_DPI. */
export async function sheetToPdf(sheet: HTMLElement): Promise<Blob> {
  const canvas = await captureSheet(sheet, PDF_DPI / 96);
  const jpeg = new Uint8Array(await (await toBlob(canvas, 'image/jpeg', JPEG_QUALITY)).arrayBuffer());
  return onePagePdf(jpeg, canvas.width, canvas.height);
}

/**
 * A PDF of ONE page, `ptW × ptH` points, holding one JPEG that fills it — the whole writer (PDF 1.4: a catalog, a page
 * tree, a page, the image as a DCTDecode XObject, the content stream that paints it, and the cross-reference table).
 */
export function onePagePdf(jpeg: Uint8Array, pxW: number, pxH: number, ptW: number = A4_PT[0], ptH: number = A4_PT[1]): Blob {
  const enc = new TextEncoder(); const parts: Uint8Array[] = []; const at: number[] = []; let len = 0;
  const put = (x: string | Uint8Array) => { const b = typeof x === 'string' ? enc.encode(x) : x; parts.push(b); len += b.length; };
  const obj = (n: number, ...body: Array<string | Uint8Array>) => { at[n] = len; put(`${n} 0 obj\n`); body.forEach(put); put('\nendobj\n'); };
  put('%PDF-1.4\n'); put(new Uint8Array([0x25, 0xe2, 0xe3, 0xcf, 0xd3, 0x0a]));   // a binary-comment line: the file is binary
  const W = ptW.toFixed(2), H = ptH.toFixed(2);
  const paint = `q ${W} 0 0 ${H} 0 0 cm /Im0 Do Q`;
  obj(1, '<< /Type /Catalog /Pages 2 0 R >>');
  obj(2, '<< /Type /Pages /Kids [3 0 R] /Count 1 >>');
  obj(3, `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${W} ${H}] /Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>`);
  obj(4, `<< /Type /XObject /Subtype /Image /Width ${pxW} /Height ${pxH} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${jpeg.length} >>\nstream\n`, jpeg, '\nendstream');
  obj(5, `<< /Length ${paint.length} >>\nstream\n${paint}\nendstream`);
  const xref = len;
  put(`xref\n0 6\n0000000000 65535 f \n${[1, 2, 3, 4, 5].map((n) => `${String(at[n]).padStart(10, '0')} 00000 n \n`).join('')}`);
  put(`trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`);
  return new Blob(parts as BlobPart[], { type: 'application/pdf' });
}

// ───────────────────────────────────────────────── J3: the file's name
/** Replaced with «_»: the characters Windows forbids in a name (and Android's FAT/exFAT; iOS forbids «/» and «:»), and the C0 controls and DEL. */
export const FORBIDDEN = /[<>:"/\\|?*\u0000-\u001f\u007f]/g;
/** Removed: bidirectional controls — an RLO in a name can make «gpj.exe» read as «exe.jpg». */
export const BIDI = /[؜‎‏‪-‮⁦-⁩]/g;
/** Windows' reserved device names: a stem that IS one of them gets «_» after it. */
const RESERVED = /^(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])$/i;
/** The whole name, extension included, in UTF-8 bytes — under every file system's 255 and room for a browser's « (1)». */
export const NAME_MAX_BYTES = 150;

const bytes = (s: string) => new TextEncoder().encode(s).length;
function clean(s: string): string {
  return s.normalize('NFC').replace(BIDI, '').replace(FORBIDDEN, '_').replace(/\s+/g, ' ').trim();
}
/** Cut to `max` UTF-8 bytes at a whole character as the reader sees it (a letter with its marks is never split). */
function cut(s: string, max: number): string {
  if (bytes(s) <= max) return s;
  const Seg = (Intl as unknown as { Segmenter?: new (l?: string, o?: { granularity: string }) => { segment(x: string): Iterable<{ segment: string }> } }).Segmenter;
  const pieces = Seg ? [...new Seg(undefined, { granularity: 'grapheme' }).segment(s)].map((x) => x.segment) : [...s];
  let out = ''; for (const p of pieces) { if (bytes(out + p) > max) break; out += p; }
  return out;
}

type Named = { id: string; name?: string; placeholder?: boolean; rings?: Array<{ raw?: string; type?: string }> };
/**
 * J3: «<ring>-<name>.<ext>» — the primary ring as the certificate prints it, the name as stored and in its own script.
 * No name: «<ring>.<ext>»; no ring: «<name>.<ext>»; neither: «<first 8 characters of the id>.<ext>», the same fallback the
 * certificate's own title uses (PROPOSED). A placeholder's stored name never names a file.
 */
export function exportFileName(b: Named, ext: 'pdf' | 'png', primaryRing: (b: Named) => string): string {
  const ring = clean(primaryRing(b) || '');
  const name = b.placeholder === true ? '' : clean(b.name || '');
  let stem = [ring, name].filter(Boolean).join('-') || clean(b.id.slice(0, 8));
  stem = cut(stem, NAME_MAX_BYTES - bytes('.' + ext)).replace(/^[. ]+|[. ]+$/g, '');   // no leading dot (hidden), no trailing dot or space (Windows)
  if (!stem) stem = b.id.slice(0, 8);
  if (RESERVED.test(stem)) stem += '_';
  return `${stem}.${ext}`;
}

// ───────────────────────────────────────────────── handing the file over
export function download(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a'); a.href = url; a.download = name; a.rel = 'noopener';
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}
