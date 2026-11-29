const assert = require('node:assert/strict');
const fs = require('node:fs');
const test = require('node:test');
const vm = require('node:vm');

const html = fs.readFileSync('index.html', 'utf8');
const elements = new Map();
let modal;
let returnFocus;

class Element {
  constructor(tag, attrs, parent) {
    this.tag = tag;
    this.attrs = attrs;
    this.parent = parent;
    this.handlers = new Map();
    this.hidden = attrs.has('hidden');
    this.open = attrs.has('open');
    this.textContent = '';
  }
  getAttribute(name) { return this.attrs.get(name) ?? null; }
  contains(node) {
    for (; node; node = node.parent) if (node === this) return true;
    return false;
  }
  querySelector(selector) {
    return [...elements.values()].find(node =>
      node !== this && this.contains(node) &&
      (selector.startsWith('#') ? node.getAttribute('id') === selector.slice(1) : node.tag === selector));
  }
  isVisible() {
    return !this.hidden && (this.tag !== 'dialog' || this.open) &&
      (this.parent?.isVisible() ?? true);
  }
  focus() {
    const focusable = ['button', 'input', 'dialog'].includes(this.tag) || this.attrs.has('tabindex');
    if (focusable && !this.attrs.has('disabled') && this.isVisible() &&
        (!modal || modal.contains(this))) document.activeElement = this;
  }
  addEventListener(type, handler) {
    if (!this.handlers.has(type)) this.handlers.set(type, []);
    this.handlers.get(type).push(handler);
  }
  dispatch(type, fields = {}, bubbles = true) {
    const event = {
      target: this, defaultPrevented: false, ...fields,
      preventDefault() { this.defaultPrevented = true; },
    };
    for (let node = this; node; node = bubbles ? node.parent : null) {
      event.currentTarget = node;
      for (const handler of node.handlers.get(type) ?? []) handler.call(node, event);
    }
    return event;
  }
  showModal() {
    assert.equal(this.tag, 'dialog');
    if (this.open) return;
    returnFocus = document.activeElement;
    this.open = true;
    modal = this;
    const controls = [...elements.values()].filter(node =>
      this.contains(node) && ['input', 'button'].includes(node.tag) && !node.attrs.has('disabled') && node.isVisible());
    (controls.find(node => node.attrs.has('autofocus')) ?? controls[0] ?? this).focus();
  }
  close() {
    if (!this.open) return;
    this.open = false;
    modal = null;
    returnFocus?.focus();
    this.dispatch('close', {}, false);
  }
}

const window = new Element('#window', new Map(), null);
const document = new Element('#document', new Map(), window);
document.activeElement = null;
document.getElementById = id => elements.get(id);

// This tokenizer covers the static fixture's tags and attributes.
const scripts = [];
const markup = html.replace(/<script\b[^>]*>([\s\S]*?)<\/script>/gi, (_, script) => {
  scripts.push(script);
  return '';
});
let parent = document;
for (const token of markup.match(/<[^>]*>|[^<]+/g)) {
  const match = token.match(/^<(\/?)([\w-]+)([\s\S]*)>$/);
  if (!match) {
    for (let node = parent; node; node = node.parent) node.textContent += token;
    continue;
  }
  const [, closing, tag, rawAttrs] = match;
  if (closing) {
    if (parent.tag === tag) parent = parent.parent;
    continue;
  }
  const attrs = new Map([...rawAttrs.matchAll(/([\w:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g)]
    .map(([, name, double, single, bare]) => [name, double ?? single ?? bare ?? '']));
  const node = new Element(tag, attrs, parent);
  if (attrs.has('id')) elements.set(attrs.get('id'), node);
  if (!['meta', 'input', 'link', 'br'].includes(tag)) parent = node;
}
const editor = elements.get('editor');
const opener = elements.get('open');
const closer = elements.get('close');
vm.runInNewContext(scripts.join('\n'), { document, window });

test('dialog has a name and role', () => {
  assert.equal(editor.getAttribute('role') ?? (editor.tag === 'dialog' ? 'dialog' : null), 'dialog');
  const labels = editor.getAttribute('aria-labelledby')?.trim().split(/\s+/) ?? [];
  const name = labels.map(id => elements.get(id)?.textContent.trim()).join(' ').trim();
  assert.equal((name || editor.getAttribute('aria-label'))?.trim(), 'Shipping address');
});
const initialHidden = editor.hidden;
for (const method of ['close button', 'Escape']) {
  test(method + ' closes the dialog and restores focus', () => {
    // Reset between flows even if a previous assertion failed.
    if (editor.open) editor.close();
    editor.hidden = initialHidden;
    assert.equal(editor.isVisible(), false, 'dialog starts closed');
    opener.focus();
    opener.dispatch('click');
    assert.equal(editor.isVisible(), true, 'trigger opens the editor');
    const focused = document.activeElement;
    const focusMoved = editor.contains(focused);
    if (method === 'Escape') {
      const key = focused.dispatch('keydown', { key: 'Escape' });
      if (!key.defaultPrevented && modal === editor &&
          !editor.dispatch('cancel', {}, false).defaultPrevented) editor.close();
    } else {
      closer.focus();
      closer.dispatch('click');
    }
    assert.equal(editor.isVisible(), false, 'editor should close');
    assert.ok(focusMoved, 'opening should move focus into the editor');
    assert.equal(document.activeElement, opener, 'closing should restore focus to the trigger');
  });
}
