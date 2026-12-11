using OpenCvSharp;
using PokemonXDImageLibrary;
using System.Text.Json;
using Windows.Globalization;
using Windows.Graphics.Imaging;
using Windows.Media.Ocr;
using Windows.Storage;

var mode = args[0];
var path = Path.GetFullPath(args[1]);
if (mode == "text") {
    var file = await StorageFile.GetFileFromPathAsync(path);
    using var stream = await file.OpenReadAsync();
    var decoder = await BitmapDecoder.CreateAsync(stream);
    using var bitmap = await decoder.GetSoftwareBitmapAsync(BitmapPixelFormat.Bgra8, BitmapAlphaMode.Premultiplied);
    var lang = args.Length > 2 ? args[2] : "ja";
    var engine = OcrEngine.TryCreateFromLanguage(new Language(lang)) ?? throw new Exception("OCR language missing: " + lang);
    var result = await engine.RecognizeAsync(bitmap);
    Console.WriteLine(JsonSerializer.Serialize(result.Lines.Select(l => new { text = l.Text, x = l.Words.Min(w => w.BoundingRect.Left), y = l.Words.Min(w => w.BoundingRect.Top), right = l.Words.Max(w => w.BoundingRect.Right), bottom = l.Words.Max(w => w.BoundingRect.Bottom) })));
} else {
    using var mat = Cv2.ImRead(path);
    if (mat.Empty()) throw new Exception("No frame");
    if (mode == "party") {
        var p = mat.GetQuickBattleParties();
        Console.WriteLine(JsonSerializer.Serialize(new[]{p.P1.Index,p.COM.Index,p.P1.HP[0],p.P1.HP[1],p.COM.HP[0],p.COM.HP[1]}));
    } else if (mode == "stats") {
        var s = mat.GetStats();
        Console.WriteLine(JsonSerializer.Serialize(new[]{s.HP,s.Attack,s.Defense,s.SpAtk,s.SpDef,s.Speed}));
    } else throw new ArgumentException(mode);
}

