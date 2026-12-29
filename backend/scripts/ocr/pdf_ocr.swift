// macOS Vision + PDFKit：把扫描版 PDF 逐页 OCR 成文本。
// 用法：swift pdf_ocr.swift <pdf路径> <起始页(1-based)> <结束页> [缩放倍率]
import Foundation
import PDFKit
import Vision
import AppKit

let args = CommandLine.arguments
guard args.count >= 3 else {
    FileHandle.standardError.write("用法: pdf_ocr <pdf> <startPage> <endPage> [scale]\n".data(using: .utf8)!)
    exit(2)
}
let pdfPath = args[1]
let startPage = Int(args[2]) ?? 1
let endPage = Int(args[3]) ?? startPage
let scale = Double(args.count > 4 ? args[4] : "2.0") ?? 2.0

guard let doc = PDFDocument(url: URL(fileURLWithPath: pdfPath)) else {
    FileHandle.standardError.write("打不开 PDF: \(pdfPath)\n".data(using: .utf8)!)
    exit(1)
}

for pageNo in startPage...min(endPage, doc.pageCount) {
    guard let page = doc.page(at: pageNo - 1) else { continue }
    let bounds = page.bounds(for: .mediaBox)
    let w = Int(bounds.width * scale), h = Int(bounds.height * scale)
    guard let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: w, pixelsHigh: h,
        bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
        colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0) else { continue }
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
    let ctx = NSGraphicsContext.current!
    ctx.cgContext.setFillColor(NSColor.white.cgColor)
    ctx.cgContext.fill(CGRect(x: 0, y: 0, width: CGFloat(w), height: CGFloat(h)))
    ctx.cgContext.scaleBy(x: CGFloat(scale), y: CGFloat(scale))
    page.draw(with: .mediaBox, to: ctx.cgContext)
    NSGraphicsContext.restoreGraphicsState()

    guard let cgImage = rep.cgImage else { continue }
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.recognitionLanguages = ["zh-Hans", "en-US"]
    request.usesLanguageCorrection = false
    let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
    do {
        try handler.perform([request])
        print("<<<PAGE \(pageNo)>>>")
        let obs = request.results ?? []
        // 按视觉顺序（从下到上）排序后反转，得到从上到下
        let sorted = obs.sorted { a, b in
            let ay = a.boundingBox.origin.y + a.boundingBox.height
            let by = b.boundingBox.origin.y + b.boundingBox.height
            if abs(ay - by) > 0.008 { return ay > by }
            return a.boundingBox.origin.x < b.boundingBox.origin.x
        }
        for o in sorted {
            if let c = o.topCandidates(1).first { print(c.string) }
        }
    } catch {
        FileHandle.standardError.write("OCR 失败 p\(pageNo): \(error)\n".data(using: .utf8)!)
    }
}
