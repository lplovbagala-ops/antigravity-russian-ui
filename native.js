"use strict";
const {dialog, app} = require('electron');
const dictionary = require('./ru.json');
const originalLabels = new WeakMap();
function translate(label) {
    if (typeof label !== 'string') return label;
    for (const key of [label, label.replace(/&/g, '')]) {
        if (Object.prototype.hasOwnProperty.call(dictionary, key)) return dictionary[key];
    }
    return label;
}
function matches(item, label) {
    return item.label === label || item.label === translate(label) || originalLabels.get(item) === label;
}
function localizeMenu(menu) {
    if (!menu) return;
    for (const item of menu.items) {
        if (!originalLabels.has(item)) originalLabels.set(item, item.label);
        // The updater uses its label as an action key on macOS.
        if (item.id !== 'check-for-updates') item.label = translate(item.label);
        if (item.submenu) localizeMenu(item.submenu);
    }
}
function localizeOptions(options) {
    if (!options || typeof options !== 'object') return options;
    const result = {...options};
    for (const key of ['title', 'message', 'detail', 'buttonLabel']) {
        if (typeof result[key] === 'string') result[key] = translate(result[key]);
    }
    if (result.buttons) result.buttons = result.buttons.map(translate);
    return result;
}
for (const name of ['showMessageBox', 'showMessageBoxSync', 'showOpenDialog', 'showOpenDialogSync',
    'showSaveDialog', 'showSaveDialogSync']) {
    const original = dialog[name].bind(dialog);
    dialog[name] = (...args) => {
        const index = args.length - 1;
        args[index] = localizeOptions(args[index]);
        return original(...args);
    };
}
app.commandLine.appendSwitch('lang', 'ru');
module.exports = {translate, localizeMenu, matches};
