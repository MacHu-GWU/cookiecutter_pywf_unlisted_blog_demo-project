// Private full-text search over the embedded index (see search_page.py).
//
// Matching is plain substring search on lowercased text, so Chinese needs no
// word segmentation. Every whitespace-separated term must match somewhere
// (AND). A CJK term with no exact hit in a page falls back to "all of its
// character pairs appear", at a lower score. Weights: id > title >
// description > folder names > body.
(function () {
    "use strict";
    var DROP_SIZE = 8;
    var TABLE_SIZE = 200;
    var W = { id: 40, title: 10, titleStart: 6, desc: 3, folders: 2, body: 1 };

    var raw = JSON.parse(document.getElementById("ss-data").textContent);
    var docs = raw.map(function (e) {
        return {
            e: e,
            id: e.blog_id.toLowerCase(),
            title: e.title.toLowerCase(),
            desc: e.description.toLowerCase(),
            // "01-markdown-features" also matches "markdown features".
            folders: (e.folders + " " + e.folders.replace(/[-_]/g, " ")).toLowerCase(),
            body: e.body.toLowerCase(),
        };
    });

    var input = document.getElementById("ss-q");
    var drop = document.getElementById("ss-drop");
    var rows = document.getElementById("ss-rows");
    var count = document.getElementById("ss-count");
    var current = [];
    var active = 0;

    var CJK = /[㐀-鿿豈-﫿]/;

    function countOf(hay, needle, cap) {
        var n = 0;
        var i = hay.indexOf(needle);
        while (i !== -1 && n < cap) {
            n += 1;
            i = hay.indexOf(needle, i + needle.length);
        }
        return n;
    }

    function exactScore(d, t) {
        var s = 0;
        if (d.id === t) s += W.id;
        else if (d.id.indexOf(t) !== -1) s += W.id / 4;
        if (d.title.indexOf(t) !== -1) {
            s += W.title;
            if (d.title.indexOf(t) === 0) s += W.titleStart;
        }
        if (d.desc.indexOf(t) !== -1) s += W.desc;
        if (d.folders.indexOf(t) !== -1) s += W.folders;
        s += W.body * countOf(d.body, t, 5);
        return s;
    }

    function pairScore(d, t) {
        if (t.length < 3 || !CJK.test(t)) return 0;
        var all = d.title + "\n" + d.desc + "\n" + d.folders + "\n" + d.body;
        for (var i = 0; i + 1 < t.length; i++) {
            if (all.indexOf(t.substr(i, 2)) === -1) return 0;
        }
        return 0.5;
    }

    function search(q) {
        var terms = q.toLowerCase().split(/\s+/).filter(Boolean);
        if (!terms.length) {
            return docs.map(function (d) { return { d: d, s: 0 }; });
        }
        var out = [];
        docs.forEach(function (d) {
            var total = 0;
            for (var i = 0; i < terms.length; i++) {
                var s = exactScore(d, terms[i]) || pairScore(d, terms[i]);
                if (!s) return;
                total += s;
            }
            out.push({ d: d, s: total });
        });
        out.sort(function (a, b) {
            return b.s - a.s || a.d.e.source_path.localeCompare(b.d.e.source_path);
        });
        return out;
    }

    function esc(s) {
        return s.replace(/[&<>"']/g, function (c) {
            return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
        });
    }

    // One pass with all terms (longest first), so a term never matches inside
    // the <mark> tags added for another one.
    function highlight(text, terms) {
        if (!terms.length) return esc(text);
        var parts = terms.slice().sort(function (a, b) { return b.length - a.length; })
            .map(function (t) { return t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); });
        var re = new RegExp(parts.join("|"), "gi");
        var out = "";
        var last = 0;
        text.replace(re, function (m, at) {
            out += esc(text.slice(last, at)) + "<mark>" + esc(m) + "</mark>";
            last = at + m.length;
            return m;
        });
        return out + esc(text.slice(last));
    }

    function snippet(e, terms) {
        var low = e.body.toLowerCase();
        for (var i = 0; i < terms.length; i++) {
            var at = low.indexOf(terms[i]);
            if (at !== -1) {
                var start = Math.max(0, at - 40);
                var end = Math.min(e.body.length, at + terms[i].length + 60);
                return (start ? "…" : "") + e.body.slice(start, end) + (end < e.body.length ? "…" : "");
            }
        }
        return e.description || e.body.slice(0, 100);
    }

    function copyButton(value, label) {
        return '<button type="button" class="ss-copy" data-copy="' + esc(value) +
            '" title="Copy ' + label + '">copy</button>';
    }

    function renderDrop(terms) {
        if (!terms.length || !current.length || document.activeElement !== input) {
            drop.hidden = true;
            return;
        }
        drop.innerHTML = current.slice(0, DROP_SIZE).map(function (r, i) {
            var e = r.d.e;
            return '<li role="option" data-i="' + i + '"' + (i === active ? ' class="active"' : "") + ">" +
                '<div class="ss-d-title">' + highlight(e.title, terms) + "</div>" +
                '<div class="ss-d-path">' + highlight(e.folders, terms) + " · " + esc(e.blog_id) + "</div></li>";
        }).join("");
        drop.hidden = false;
    }

    function renderTable(terms) {
        var shown = current.slice(0, TABLE_SIZE);
        count.textContent = terms.length
            ? "找到 " + current.length + " 篇" + (current.length > TABLE_SIZE ? ", 显示前 " + TABLE_SIZE + " 篇" : "")
            : "共 " + docs.length + " 篇, 输入关键词开始搜索";
        rows.innerHTML = shown.map(function (r) {
            var e = r.d.e;
            var path = e.github_url
                ? '<a href="' + esc(e.github_url) + '" target="_blank" rel="noopener noreferrer">' + highlight(e.source_path, terms) + "</a>"
                : highlight(e.source_path, terms);
            var kind = e.kind === "subgroup" ? '<span class="ss-kind">系列</span>' : "";
            return "<tr>" +
                "<td>" + path + copyButton(e.github_url || e.source_path, "path") + "</td>" +
                "<td>" + kind + '<a href="' + esc(e.url) + '" rel="noreferrer">' + highlight(e.title, terms) + "</a>" +
                copyButton(e.url, "link") +
                (terms.length ? '<div class="ss-snip">' + highlight(snippet(e, terms), terms) + "</div>" : "") +
                "</td>" +
                '<td><span class="ss-id">' + esc(e.blog_id) + "</span>" + copyButton(e.blog_id, "ID") + "</td>" +
                "</tr>";
        }).join("");
    }

    function update() {
        var q = input.value.trim();
        var terms = q.toLowerCase().split(/\s+/).filter(Boolean);
        current = search(q);
        active = 0;
        renderDrop(terms);
        renderTable(terms);
    }

    function terms() {
        return input.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    }

    function open(i, newTab) {
        var r = current[i];
        if (!r) return;
        if (newTab) window.open(r.d.e.url, "_blank", "noopener,noreferrer");
        else window.location.href = r.d.e.url;
    }

    input.addEventListener("input", update);
    input.addEventListener("focus", function () { renderDrop(terms()); });
    // Hide a moment after blur (so a click on the dropdown still lands), but
    // not if the box got the focus back in the meantime.
    input.addEventListener("blur", function () {
        setTimeout(function () {
            if (document.activeElement !== input) drop.hidden = true;
        }, 150);
    });
    input.addEventListener("keydown", function (ev) {
        var n = Math.min(DROP_SIZE, current.length);
        if (ev.key === "ArrowDown" && n) {
            active = (active + 1) % n;
            renderDrop(terms());
            ev.preventDefault();
        } else if (ev.key === "ArrowUp" && n) {
            active = (active - 1 + n) % n;
            renderDrop(terms());
            ev.preventDefault();
        } else if (ev.key === "Enter" && terms().length) {
            open(active, ev.metaKey || ev.ctrlKey);
            ev.preventDefault();
        } else if (ev.key === "Escape") {
            if (!drop.hidden) drop.hidden = true;
            else input.blur();
        }
    });
    drop.addEventListener("mousedown", function (ev) {
        var li = ev.target.closest("li");
        if (!li) return;
        ev.preventDefault();
        open(Number(li.getAttribute("data-i")), ev.metaKey || ev.ctrlKey);
    });

    document.addEventListener("keydown", function (ev) {
        if (ev.key === "/" && document.activeElement !== input) {
            input.focus();
            input.select();
            ev.preventDefault();
        }
    });

    // Same approach as copy.js on the blog pages: the Clipboard API, and the
    // textarea fallback when it is missing or refuses.
    function fallbackCopy(text) {
        var ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        try { document.execCommand("copy"); } catch (e) {}
        document.body.removeChild(ta);
    }

    function copyText(text) {
        if (navigator.clipboard && navigator.clipboard.writeText) {
            return navigator.clipboard.writeText(text).catch(function () {
                fallbackCopy(text);
            });
        }
        fallbackCopy(text);
        return Promise.resolve();
    }

    rows.addEventListener("click", function (ev) {
        var btn = ev.target.closest(".ss-copy");
        if (!btn) return;
        copyText(btn.getAttribute("data-copy")).then(function () {
            btn.textContent = "✓";
            setTimeout(function () { btn.textContent = "copy"; }, 1200);
        });
    });

    update();
    input.focus();
})();
