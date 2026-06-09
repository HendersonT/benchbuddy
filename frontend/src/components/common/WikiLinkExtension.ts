import { Extension } from '@tiptap/core';
import { Plugin, PluginKey } from '@tiptap/pm/state';
import { Decoration, DecorationSet } from '@tiptap/pm/view';
import Suggestion, { type SuggestionOptions } from '@tiptap/suggestion';

export interface WikiLinkSuggestionItem {
  type: string;
  id: string;
  name: string;
  subtitle: string;
}

export interface WikiLinkOptions {
  // Called when the user picks a suggestion. The chosen value is inserted
  // into the editor as `[[name]]` plain text — it stays as text in the
  // markdown source. Decorations make it look like a link.
  suggestion: Omit<SuggestionOptions<WikiLinkSuggestionItem>, 'editor'>;
  // Called when a `[[X]]` decoration is clicked in editable=false mode.
  onLinkClick?: (target: string) => void;
}

export const WikiLinkPluginKey = new PluginKey('wikiLink');
export const WikiLinkDecoPluginKey = new PluginKey('wikiLinkDecorations');

const WIKI_LINK_RE = /\[\[([^\[\]\n|]+?)(?:\|[^\[\]\n]+)?\]\]/g;

function buildDecorations(doc: any): DecorationSet {
  const decos: Decoration[] = [];
  doc.descendants((node: any, pos: number) => {
    if (!node.isText || !node.text) return;
    const text: string = node.text;
    WIKI_LINK_RE.lastIndex = 0;
    let m: RegExpExecArray | null;
    while ((m = WIKI_LINK_RE.exec(text)) !== null) {
      const start = pos + m.index;
      const end = start + m[0].length;
      const target = m[1].trim();
      decos.push(
        Decoration.inline(start, end, {
          class: 'wiki-link',
          'data-wiki-target': target,
        }),
      );
    }
  });
  return DecorationSet.create(doc, decos);
}

export const WikiLink = Extension.create<WikiLinkOptions>({
  name: 'wikiLink',

  addOptions() {
    return {
      suggestion: {
        char: '[[',
        startOfLine: false,
        pluginKey: WikiLinkPluginKey,
        command: ({ editor, range, props }) => {
          // Replace the trigger range with the chosen page name as plain text.
          editor
            .chain()
            .focus()
            .insertContentAt(range, `[[${props.name}]] `)
            .run();
        },
      },
    };
  },

  addProseMirrorPlugins() {
    const opts = this.options;
    return [
      Suggestion({
        editor: this.editor,
        ...opts.suggestion,
      }),
      new Plugin({
        key: WikiLinkDecoPluginKey,
        state: {
          init: (_c, { doc }) => buildDecorations(doc),
          apply: (tr, old) =>
            tr.docChanged ? buildDecorations(tr.doc) : old,
        },
        props: {
          decorations(state) {
            return this.getState(state);
          },
          handleClick(view, _pos, event) {
            const target = (event.target as HTMLElement | null)?.closest(
              '[data-wiki-target]',
            ) as HTMLElement | null;
            if (!target) return false;
            if (view.editable) return false; // editable mode: cursor placement wins
            const text = target.getAttribute('data-wiki-target');
            if (text && opts.onLinkClick) {
              opts.onLinkClick(text);
              return true;
            }
            return false;
          },
        },
      }),
    ];
  },
});
