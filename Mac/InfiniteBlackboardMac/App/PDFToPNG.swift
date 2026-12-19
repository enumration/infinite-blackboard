// Offline, two-pass vector PDF -> high-resolution PNG renderer.
// Usage: blackboard-pdf-render input.pdf output.png [dpi] [content_width_px]
// The requested width is that of the *visible PDF content*, not of the page.
// This matters for LaTeX figures whose page box is much larger than their ink.
import Foundation
import CoreGraphics
import ImageIO

func fail(_ reason: String) -> Never {
    fputs("PDF描画エラー: \(reason)\n", stderr)
    exit(1)
}

let args = CommandLine.arguments
if args.count < 3 || args.count > 5 {
    fail("使用法: blackboard-pdf-render input.pdf output.png [dpi] [content_width_px]")
}
let dpi = args.count >= 4 ? (Double(args[3]) ?? 600) : 600
let requestedContentWidth = args.count == 5 ? (Int(args[4]) ?? 0) : 0
if !dpi.isFinite || dpi < 36 || dpi > 1600 { fail("DPIは36〜1600で指定してください") }
if requestedContentWidth < 0 || requestedContentWidth > 8192 { fail("描画内容の目標幅は8192px以下です") }

let pdfURL = URL(fileURLWithPath: args[1])
let pngURL = URL(fileURLWithPath: args[2])
guard let document = CGPDFDocument(pdfURL as CFURL), let page = document.page(at: 1) else {
    fail("PDFの第1ページを読み込めません")
}
let pageBounds = page.getBoxRect(.cropBox)
let pageW = Double(pageBounds.width), pageH = Double(pageBounds.height)
if !(pageW > 0 && pageH > 0 && pageW.isFinite && pageH.isFinite) { fail("PDFのページ領域が不正です") }
print("BLACKBOARD_PAGE_WIDTH_PT=\(pageW)")

func bitmapContext(_ width: Int, _ height: Int) -> CGContext? {
    let colors = CGColorSpaceCreateDeviceRGB()
    let info = CGImageAlphaInfo.premultipliedLast.rawValue | CGBitmapInfo.byteOrder32Big.rawValue
    return CGContext(data: nil, width: width, height: height, bitsPerComponent: 8,
                     bytesPerRow: 0, space: colors, bitmapInfo: info)
}

func render(_ page: CGPDFPage, in context: CGContext, transform: CGAffineTransform) {
    context.clear(CGRect(x: 0, y: 0, width: CGFloat(context.width), height: CGFloat(context.height)))
    context.setAllowsAntialiasing(true)
    context.setShouldAntialias(true)
    context.interpolationQuality = .high
    context.concatenate(transform)
    context.drawPDFPage(page)
}

// First pass: render the entire page only for detecting visible content.
// No low-resolution bitmap from this pass is used in the final PNG.
let probeLongEdge = 2400.0
let probeScale = min(20.0, probeLongEdge / max(pageW, pageH))
let probeW = max(1, Int(ceil(pageW * probeScale)))
let probeH = max(1, Int(ceil(pageH * probeScale)))
guard let probe = bitmapContext(probeW, probeH) else { fail("描画範囲検出用のメモリが不足しています") }
let probeTransform = page.getDrawingTransform(.cropBox,
    rect: CGRect(x: 0, y: 0, width: CGFloat(probeW), height: CGFloat(probeH)),
    rotate: 0, preserveAspectRatio: true)
render(page, in: probe, transform: probeTransform)

guard let ptr = probe.data?.assumingMemoryBound(to: UInt8.self) else { fail("描画範囲の検出に失敗しました") }
let bytesPerRow = probe.bytesPerRow
var opaquePixelCount = 0
var visiblePixelCount = 0
var left = probeW, right = -1, bottom = probeH, top = -1
for y in 0..<probeH {
    for x in 0..<probeW {
        let offset = y * bytesPerRow + x * 4
        if ptr[offset + 3] > 6 { opaquePixelCount += 1 }
    }
}
// If the PDF contains a full-page white rectangle, alpha alone is not an
// ink detector; identify nonwhite pixels without deleting light-grey labels.
let hasOpaqueBackground = opaquePixelCount > (probeW * probeH * 95 / 100)
for y in 0..<probeH {
    for x in 0..<probeW {
        let offset = y * bytesPerRow + x * 4
        let a = ptr[offset + 3]
        let visible = hasOpaqueBackground
            ? (a > 6 && (ptr[offset] < 251 || ptr[offset+1] < 251 || ptr[offset+2] < 251))
            : (a > 6)
        if visible {
            visiblePixelCount += 1
            left = min(left, x); right = max(right, x)
            bottom = min(bottom, y); top = max(top, y)
        }
    }
}

if visiblePixelCount == 0 {
    // An empty/fully white PDF cannot be cropped reliably. Keep the page.
    left = 0; bottom = 0; right = probeW-1; top = probeH-1
    fputs("注意: PDFの描画領域を検出できなかったためページ全体を描画します。\n", stderr)
}
// Safety bleed of ~2.5 PDF points: keeps labels, arrowheads and faint strokes.
let pxPerPoint = min(Double(probeW)/pageW, Double(probeH)/pageH)
let bleed = max(3, Int(ceil(pxPerPoint * 2.5)))
let minX = max(0, left - bleed)
let minY = max(0, bottom - bleed)
let maxX = min(probeW, right + bleed + 1)
let maxY = min(probeH, top + bleed + 1)
let inkW = max(1, maxX - minX), inkH = max(1, maxY - minY)
print("BLACKBOARD_PROBE_SIZE_PX=\(probeW)x\(probeH)")
print("BLACKBOARD_PROBE_CONTENT_PX=\(inkW)x\(inkH)")

// Second pass: render the *PDF vectors* again, this time with the detected
// content rectangle filling the requested bitmap width. Never upscale the
// first-pass PNG. A page with 3% ink width still yields a 4096px ink image.
let estimatedContentWidthPt = pageW * Double(inkW) / Double(probeW)
let desired = requestedContentWidth > 0
    ? Double(requestedContentWidth)
    : max(1.0, estimatedContentWidthPt * dpi / 72.0)
var multiplier = desired / Double(inkW)
// Keep the output under 64 million pixels and 12k pixels per edge.
let maxPixels = 64_000_000.0
multiplier = min(multiplier, 12000.0 / Double(max(inkW, inkH)))
multiplier = min(multiplier, sqrt(maxPixels / (Double(inkW) * Double(inkH))))
let outputW = max(1, Int(ceil(Double(inkW) * multiplier)))
let outputH = max(1, Int(ceil(Double(inkH) * multiplier)))
guard let output = bitmapContext(outputW, outputH) else { fail("高解像度描画用のメモリが不足しています") }
output.clear(CGRect(x: 0, y: 0, width: CGFloat(outputW), height: CGFloat(outputH)))
output.setAllowsAntialiasing(true)
output.setShouldAntialias(true)
output.interpolationQuality = .high
// Reuse the exact PDF->probe transform, then translate and scale in *probe*
// pixel coordinates so the crop aligns without allocating a giant page bitmap.
output.scaleBy(x: CGFloat(multiplier), y: CGFloat(multiplier))
output.translateBy(x: -CGFloat(minX), y: -CGFloat(minY))
output.concatenate(probeTransform)
output.drawPDFPage(page)

guard let image = output.makeImage() else { fail("高解像度画像を取り出せません") }
guard let destination = CGImageDestinationCreateWithURL(pngURL as CFURL,
    "public.png" as CFString, 1, nil) else { fail("PNGの書込先を作成できません") }
CGImageDestinationAddImage(destination, image, nil)
if !CGImageDestinationFinalize(destination) { fail("PNGの保存に失敗しました") }
print("BLACKBOARD_CONTENT_WIDTH_PT=\(estimatedContentWidthPt)")
print("BLACKBOARD_OUTPUT_SIZE_PX=\(outputW)x\(outputH)")
print("BLACKBOARD_OUTPUT_TARGET_PX=\(requestedContentWidth)")
