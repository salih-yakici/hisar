"""Ad / değer çifti örnekleri (KAY3 Ş1, Ş2): değerin her sözcüğü "GIZLI" taşır, komşu alan "komsu"tır. JSON örnekleri
eski çözümün (`json.loads` ile bütün metin) gizledikleridir; hiçbirinde gerileme olmaz."""
import json

VALUE = "GIZLI1 GIZLI2"
PAIR = {"name": "password", "value": VALUE, "note": "komsu"}
JSON_PAIRS = {
    "name önce": PAIR,
    "value önce": {"note": "komsu", "value": VALUE, "name": "password"},
    "key": {"key": "apiKey", "value": VALUE, "note": "komsu"},
    "büyük harf": {"Value": VALUE, "Name": "PASSWORD", "NOTE": "komsu"},
    "noktalı ad": {"name": "db.password", "value": VALUE, "note": "komsu"},
    "başlık": {"name": "Authorization", "value": VALUE, "note": "komsu"},
    "alt çizgili": {"KEY": "api_key", "VALUE": VALUE, "note": "komsu"},
    "arada alan": {"name": "password", "type": "text", "n": 5, "value": VALUE, "note": "komsu"},
    "arada nesne": {"name": "password", "meta": {"a": {"b": 1}}, "value": VALUE, "note": "komsu"},
    "arada nesneli liste": {"value": VALUE, "tags": ["a", {"b": [2]}], "name": "password", "note": "komsu"},
    "listede iki çift": [PAIR, {"name": "Accept", "value": "komsu"}, {**PAIR, "name": "token"}],
    "iç içe": {"env": [{"c": {"vars": [PAIR]}}], "note": "komsu"},
    "değerde işaretler": {"name": "password", "value": 'GIZLI1", } ] \' {GIZLI2', "note": "komsu"},
    "değerde satır sonu": {"name": "password", "value": "GIZLI1\nGIZLI2", "note": "komsu"},
    "değer nesne": {"name": "password", "value": {"a": ["GIZLI1", {"b": "GIZLI2"}]}, "note": "komsu"},
    "değer liste": {"value": ["GIZLI1", {"b": "}GIZLI2"}], "name": "password", "note": "komsu"},
    "adda kaçış": {"value": VALUE, "name": "Kullanıcı şifresi", "note": "komsu"},
}
AS_JSON = {name: json.dumps(value, ensure_ascii=name == "adda kaçış") for name, value in JSON_PAIRS.items()}
IN_TEXT = {
    "girintili": json.dumps([PAIR], ensure_ascii=False, indent=2),
    "satır satır": "\n".join([AS_JSON["name önce"]] * 2),
    "tek tırnak": str(PAIR),
    "tek tırnak, arada nesne": str(JSON_PAIRS["arada nesne"]),
    "kaçışlı": AS_JSON["name önce"].replace('"', '\\"'),
    "kaçışlı, arada nesne": json.dumps({"text": AS_JSON["arada nesne"]}, ensure_ascii=False),
    "kaçışlı, adda kaçış": json.dumps({"text": AS_JSON["adda kaçış"]}),
    "kaçışlı, sonu ters bölü": json.dumps({"text": json.dumps({"path": "C:\\", **PAIR})}),
    "kaçışlı, sonu ters bölü, value önce": json.dumps({"text": json.dumps(
        {"value": VALUE + "\\", "path": "C:\\", "name": "password", "note": "komsu"})}),
    "demet": str({"name": "password", "value": ("GIZLI1", "GIZLI2"), "note": "komsu"}),
    "metinde tek tırnak": str({"body": AS_JSON["value önce"]}),
    "çıkış kodu": "çıkış kodu: 0\nstdout:\n" + AS_JSON["name önce"],
    "HTTP": "HTTP 401 [api]: " + AS_JSON["arada nesne"],
    "kesme işareti": "Ankara'nın sonucu: " + AS_JSON["value önce"],
    "kapanmamış tırnak": 'ekran 15" it\'s: ' + AS_JSON["arada nesneli liste"],
    "önceki satırda kapanmamış": 'if x { echo "a\n' + AS_JSON["arada nesne"],
}
SAMPLES = AS_JSON | IN_TEXT
OPEN = {
    "kesik değer": '{"name":"password","value":"GIZLI1, GIZLI2',
    "kesik nesne": '{"name":"password","value":{"a":"GIZLI1","b":["GIZLI2"',
    "kesik, value önce": '{"value":"GIZLI1 GIZLI2","name":"password"',
    "kesik ad": '{"value":"GIZLI1 GIZLI2","name":"password',
    "satır sonunu aşan": '{"name":"password","value":"GIZLI1\nGIZLI2", "a": 1}',
}
NOT_PAIRS = (
    '{"name":"password"},{"value":"açık"}', '{"name":"password","child":{"value":"açık"}}',
    '[{"value":"açık"},{"name":"password"}]', '{"name":"max_tokens","value":5}', '{"name":"token_count","value":5}',
    '{"name":["password"],"value":"açık"}', '{"value":"açık","child":{"name":"password"}}', 'name password value açık',
)
WORST = ('"name":"password",', '{"name":"password",', '{"value":"x",', "{", '{"name":"password","value":"', '"value":"',
         '"name":"', '{"value":"{', "{]",
         "\\'", "'\\", '\\\\\\"', '\\"' + "\\" * 400 + "\n")
