(function () {
    function copyText(text, btn) {
        var done = function () {
            var original = btn.dataset.originalText || btn.textContent;
            btn.dataset.originalText = original;
            btn.textContent = "Copied!";
            btn.classList.add("copied");
            setTimeout(function () {
                btn.textContent = original;
                btn.classList.remove("copied");
            }, 1500);
        };
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(text).then(done, function () {
                fallbackCopy(text, done);
            });
        } else {
            fallbackCopy(text, done);
        }
    }
    function fallbackCopy(text, done) {
        var ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        try { document.execCommand("copy"); } catch (e) {}
        document.body.removeChild(ta);
        done();
    }
    document.querySelectorAll(".code-copy-btn").forEach(function (btn) {
        btn.addEventListener("click", function () {
            var block = btn.closest(".code-block");
            if (!block) return;
            var codeCell = block.querySelector("td.code");
            var src;
            if (codeCell) {
                src = codeCell.innerText;
            } else {
                var pre = block.querySelector("pre");
                src = pre ? pre.innerText : "";
            }
            copyText(src.replace(/\n$/, ""), btn);
        });
    });
})();
