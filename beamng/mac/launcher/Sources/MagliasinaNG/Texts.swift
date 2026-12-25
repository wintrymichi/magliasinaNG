import Foundation

/// The texts: those of the Windows launcher (build_app.sh takes them out of Core/Text.cs and Lang/*.txt) and, over them, the Mac's
/// own (Texts/<code>.txt).
enum T {
    static let languages = [("it", "Italiano", "it_CH"), ("en", "English", "en_GB"), ("de", "Deutsch", "de_CH"), ("fr", "Français", "fr_CH"),
                            ("es", "Español", "es_ES"), ("pt", "Português", "pt_BR"), ("pl", "Polski", "pl_PL"), ("ru", "Русский", "ru_RU"), ("uk", "Українська", "uk_UA")]
    private(set) static var lang = "en"
    private(set) static var locale = Locale(identifier: "en_GB")
    private static var texts: [String: String] = [:]

    static func use(_ setting: String) {
        let wanted = setting == "auto" ? String((Locale.preferredLanguages.first ?? "en").prefix(2)) : setting
        let l = languages.first { $0.0 == wanted } ?? languages[1]
        lang = l.0
        locale = Locale(identifier: l.2)
        texts = [:]
        for name in ["en", "mac.en", lang, "mac." + lang] { texts.merge(read(name)) { $1 } }
    }

    private static func read(_ name: String) -> [String: String] {
        guard let f = Bundle.main.resourceURL?.file("Texts/\(name).txt"), let s = try? String(contentsOf: f, encoding: .utf8) else { return [:] }
        var out: [String: String] = [:]
        for line in s.split(separator: "\n") {
            guard let eq = line.firstIndex(of: "=") else { continue }
            out[String(line[..<eq])] = line[line.index(after: eq)...].replacingOccurrences(of: "\\\\", with: "\u{0}")
                .replacingOccurrences(of: "\\n", with: "\n").replacingOccurrences(of: "\u{0}", with: "\\")
        }
        return out
    }

    static subscript(_ key: String) -> String { texts[key] ?? key }

    static func f(_ key: String, _ args: CustomStringConvertible...) -> String {
        var s = self[key]
        for (i, a) in args.enumerated() { s = s.replacingOccurrences(of: "{\(i)}", with: a.description) }
        return s
    }

    static func size(_ n: Int64) -> String {
        let (v, digits, unit) = n >= 1 << 30 ? (Double(n) / Double(1 << 30), 1, 2) : n >= 1 << 20 ? (Double(n) / Double(1 << 20), 0, 1) : (max(1, Double(n / 1024)), 0, 0)
        let units = lang == "fr" ? ["Ko", "Mo", "Go"] : lang == "ru" || lang == "uk" ? ["КБ", "МБ", "ГБ"] : ["KB", "MB", "GB"]
        return String(format: "%.\(digits)f", locale: locale, v) + " " + units[unit]
    }

    static func date(_ d: Date) -> String {
        let f = DateFormatter()
        f.locale = locale
        f.setLocalizedDateFormatFromTemplate("dMMMMyyyy")
        return f.string(from: d)
    }

    static func duration(_ s: Double) -> String {
        if s < 60 { return self.f("seconds", max(1, Int(s))) }
        if s < 3600 { return self.f("minutes", Int((s / 60).rounded(.up))) }
        return self.f("hours", Int(s / 3600), Int(s / 60) % 60)
    }
}
