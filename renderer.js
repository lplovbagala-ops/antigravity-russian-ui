// Runs in the isolated preload world of the local Antigravity Hub only.
(() => {
    if (location.protocol !== 'https:' || location.hostname !== '127.0.0.1' || window.top !== window) return;
    const dictionary = __RU_DICTIONARY__;
    const excluded = [
        'script', 'style', 'pre', 'code', 'textarea', 'input',
        '[contenteditable]:not([contenteditable="false"])', '.monaco-editor', '.cm-editor',
        '[data-testid="user-message-content"]', '[data-testid="teammate-message-content"]',
        '[data-testid="agent-message-bubble"]', '[data-testid="session-message-quote-block"]',
        '[data-testid="automation-instructions-markdown"]', '[data-testid="vcs-commit-message"]',
        '[data-quotable="true"]', '[data-radix-scroll-area-viewport] .select-text',
        '.markdown', '.markdown-body', '.md-content', '[aria-label="File path breadcrumbs"]'
    ].join(',');
    const attributes = ['title', 'aria-label', 'placeholder', 'data-placeholder', 'alt'];
    function translate(value) {
        if (!value || !/[A-Za-z]/.test(value)) return value;
        const key = value.trim().replace(/\s+/g, ' ');
        let result = Object.prototype.hasOwnProperty.call(dictionary, key) ? dictionary[key] : undefined;
        if (!result) {
            const patterns = [
                [/^Select model, current: (.+)$/, 'Выбрать модель, текущая — $1'],
                [/^Select project, current: (.+)$/, 'Выбрать проект, текущий — $1'],
                [/^Agent permissions preset selector, current: (.+)$/, 'Режим разрешений агента — $1'],
                [/^Conversation: (.+)$/, 'Диалог — $1'],
                [/^Close (.+)$/, 'Закрыть $1'],
                [/^Hey (.+), what should we build today\?$/, '$1, что создадим сегодня?'],
                [/^Good to see you, (.+)\. What's next\?$/, 'Рад вас видеть, $1. Что дальше?'],
                [/^Welcome back, (.+)\. Where should we pick up\?$/, 'С возвращением, $1. На чём продолжим?'],
                [/^Where the agent runs, current: (.+)$/, 'Среда выполнения агента — $1'],
                [/^Worked for (.+)$/, 'Работал $1'],
                [/^(\d+) files? changed$/, 'Изменено файлов — $1']
            ];
            for (const [pattern, replacement] of patterns) {
                if (pattern.test(key)) {
                    result = key.replace(pattern, replacement);
                    for (const label of ['Request Review', 'Full Access', 'No Project', 'This Computer']) {
                        if (dictionary[label]) result = result.replace(label, dictionary[label]);
                    }
                    break;
                }
            }
        }
        return result ? value.slice(0, value.length - value.trimStart().length) + result +
            value.slice(value.trimEnd().length) : value;
    }
    function translateText(node) {
        const parent = node.parentElement;
        if (!parent) return;
        if (parent.closest(excluded) && !parent.closest('button,[role="button"],[role="menuitem"]')) return;
        // Titles, file names and paths are user content even when they match a UI label.
        if (parent.closest('a[href*="/c/"], [data-testid*="file-name"], [data-testid*="project-name"]')) return;
        const translated = translate(node.nodeValue);
        if (translated !== node.nodeValue) node.nodeValue = translated;
    }
    function translateAttributes(element) {
        if (element.closest('script,style,pre,code')) return;
        for (const attribute of attributes) {
            const current = element.getAttribute(attribute);
            const translated = translate(current);
            if (translated !== current) element.setAttribute(attribute, translated);
        }
    }
    function visit(root) {
        if (!root.isConnected) return;
        if (root.nodeType === Node.TEXT_NODE) return translateText(root);
        if (root.nodeType !== Node.ELEMENT_NODE) return;
        translateAttributes(root);
        const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
        while (walker.nextNode()) {
            const node = walker.currentNode;
            if (node.nodeType === Node.TEXT_NODE) translateText(node);
            else translateAttributes(node);
        }
    }
    function start() {
        document.documentElement.lang = 'ru';
        visit(document.body);
        let scheduled = false;
        const pending = new Set();
        new MutationObserver(records => {
            for (const record of records) {
                if (record.type === 'childList') for (const node of record.addedNodes) pending.add(node);
                else pending.add(record.target);
            }
            if (!scheduled && pending.size) {
                scheduled = true;
                requestAnimationFrame(() => {
                    scheduled = false;
                    const roots = [...pending];
                    pending.clear();
                    for (const root of roots) visit(root);
                });
            }
        }).observe(document.body, {subtree: true, childList: true, characterData: true,
            attributes: true, attributeFilter: attributes});
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, {once: true});
    else start();
})();
