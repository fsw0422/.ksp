// Print each text line of a PDF with its page and position, tab-separated:
//   page <TAB> y <TAB> x <TAB> text
// PDF y grows upward, so an amount sits at about the same y as its form label.
// macOS only, no installs: osascript -l JavaScript pdf_lines.js file.pdf
ObjC.import('PDFKit');

var MEDIA_BOX = 0; // kPDFDisplayBoxMediaBox

function linesOfPage(page, number) {
  var selection = page.selectionForRect(page.boundsForBox(MEDIA_BOX));
  if (!selection || selection.isNil()) return [];
  var lines = selection.selectionsByLine;
  var out = [];
  for (var i = 0; i < lines.count; i++) {
    var line = lines.objectAtIndex(i);
    var box = line.boundsForPage(page);
    out.push([number, Math.round(box.origin.y), Math.round(box.origin.x), line.string.js].join('\t'));
  }
  return out;
}

function run(argv) {
  if (argv.length !== 1) throw new Error('Usage: osascript -l JavaScript pdf_lines.js file.pdf');
  var doc = $.PDFDocument.alloc.initWithURL($.NSURL.fileURLWithPath(argv[0]));
  if (!doc || doc.isNil()) throw new Error('Cannot open ' + argv[0]);
  var out = [];
  for (var p = 0; p < doc.pageCount; p++) out = out.concat(linesOfPage(doc.pageAtIndex(p), p + 1));
  return out.join('\n');
}
