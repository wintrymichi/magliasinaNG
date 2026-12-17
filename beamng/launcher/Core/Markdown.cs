using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Text.RegularExpressions;
using System.Windows;
using System.Windows.Documents;
using System.Windows.Media;

namespace MagliasinaLauncher.Core
{
    /// <summary>The release notes (GitHub markdown) as a FlowDocument: headings, paragraphs, bullet lists, **bold**,
    /// `code` and links. Images and tables are left out: the launcher shows the text.</summary>
    public static class Markdown
    {
        public static FlowDocument Render(string md, Brush ink, Brush muted, Brush accent, FontFamily heading)
        {
            var doc = new FlowDocument
            {
                PagePadding = new Thickness(0, 0, 8, 0),
                FontFamily = new FontFamily("Segoe UI"),
                FontSize = 13.5,
                Foreground = ink,
                TextAlignment = TextAlignment.Left,
                LineHeight = 20,
            };
            List list = null;
            var para = new List<string>();
            string listItem = null;

            void FlushPara()
            {
                if (para.Count == 0) return;
                var p = new Paragraph { Margin = new Thickness(0, 0, 0, 10) };
                Inline(p.Inlines, string.Join(" ", para), accent);
                doc.Blocks.Add(p);
                para.Clear();
            }
            void FlushItem()
            {
                if (listItem == null) return;
                var p = new Paragraph { Margin = new Thickness(0, 0, 0, 5) };
                Inline(p.Inlines, listItem, accent);
                list.ListItems.Add(new ListItem(p));
                listItem = null;
            }
            void FlushList()
            {
                FlushItem();
                if (list != null) { doc.Blocks.Add(list); list = null; }
            }

            foreach (var raw in (md ?? "").Replace("\r", "").Split('\n'))
            {
                string line = raw.TrimEnd();
                string t = line.Trim();
                if (t.Length == 0) { FlushPara(); FlushList(); continue; }
                if (t.StartsWith("![") || t.StartsWith("<img") || t.StartsWith("|")) continue;   // pictures, tables
                var h = Regex.Match(t, @"^(#{1,6})\s+(.*)$");
                if (h.Success)
                {
                    FlushPara(); FlushList();
                    var p = new Paragraph
                    {
                        Margin = new Thickness(0, doc.Blocks.Count == 0 ? 0 : 10, 0, 6),
                        FontFamily = heading,
                        FontWeight = FontWeights.Bold,
                        FontSize = h.Groups[1].Value.Length <= 2 ? 17 : 15,
                    };
                    Inline(p.Inlines, h.Groups[2].Value, accent);
                    doc.Blocks.Add(p);
                    continue;
                }
                var b = Regex.Match(line, @"^\s*[-*+]\s+(.*)$");
                if (b.Success)
                {
                    FlushPara();
                    FlushItem();
                    if (list == null)
                        list = new List { MarkerStyle = TextMarkerStyle.Disc, Margin = new Thickness(0, 0, 0, 10), Padding = new Thickness(18, 0, 0, 0) };
                    listItem = b.Groups[1].Value;
                    continue;
                }
                if (listItem != null && char.IsWhiteSpace(line[0])) { listItem += " " + t; continue; }   // a wrapped item
                if (listItem != null) FlushList();
                para.Add(t);
            }
            FlushPara();
            FlushList();
            return doc;
        }

        static readonly Regex Tokens = new Regex(@"\*\*(.+?)\*\*|`([^`]+)`|\[([^\]]+)\]\((https?://[^)\s]+)\)|(?<!\*)\*(?!\s)([^*]+?)\*(?!\*)");

        static void Inline(InlineCollection into, string text, Brush accent)
        {
            int at = 0;
            foreach (Match m in Tokens.Matches(text))
            {
                if (m.Index > at) into.Add(new Run(text.Substring(at, m.Index - at)));
                if (m.Groups[1].Success) into.Add(new Bold(new Run(m.Groups[1].Value)));
                else if (m.Groups[2].Success)
                    into.Add(new Run(m.Groups[2].Value) { FontFamily = new FontFamily("Consolas"), FontSize = 12.5 });
                else if (m.Groups[3].Success)
                {
                    var link = new Hyperlink(new Run(m.Groups[3].Value)) { NavigateUri = new Uri(m.Groups[4].Value), Foreground = accent };
                    link.RequestNavigate += (s, e) =>
                    {
                        try { Process.Start(new ProcessStartInfo(e.Uri.AbsoluteUri) { UseShellExecute = true }); } catch { }
                        e.Handled = true;
                    };
                    into.Add(link);
                }
                else into.Add(new Italic(new Run(m.Groups[5].Value)));
                at = m.Index + m.Length;
            }
            if (at < text.Length) into.Add(new Run(text.Substring(at)));
        }
    }
}
