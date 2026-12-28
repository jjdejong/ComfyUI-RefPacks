import json
import unittest

import test_refpacks as h
from bexplains_refpacks.viewer_chain import chain_reference
from test_reference_sets import common, nodes


class ImageSelectionTests(unittest.TestCase):
    def test_disabled_pack_does_not_mark_the_previous_group_as_added(self):
        path = nodes.ROOT / 'single.safetensors'
        h.storage.save_pack(h.pack(), path)
        first = {'op': 'file', 'kind': 'asset', 'filename': path.name}
        second = {**first, 'disabled_images': json.dumps({'filename': path.name, 'disabled': [1]})}
        recipe = {'op': 'add', 'pack': second, 'references': {'op': 'add', 'pack': first}}
        preview = {}
        refs = chain_reference(recipe, lambda kind, name: path, preview=preview)
        self.assertEqual(len(refs['groups']), 1)
        self.assertFalse(preview['added'])

    def test_selection_is_local_to_the_loader_and_preserves_labels(self):
        filename = 'views.safetensors'
        path = nodes.ROOT / filename
        h.storage.save_pack(common.set_labels(h.pack(count=3), 'portrait\nback view\nleft hand'), path)
        loader = nodes.BExplainsLoadRefPack()
        selection = json.dumps({'filename': filename, 'disabled': [2]})
        selected, = loader.load(filename, True, selection)
        self.assertEqual([e['label'] for e in selected['entries']], ['portrait', 'left hand'])
        self.assertEqual(selected['entries'][1]['latent'].mean().item(), 2)
        self.assertNotEqual(loader.IS_CHANGED(filename, True, selection), loader.IS_CHANGED(filename, True))
        self.assertEqual(len(loader.load(filename, True)[0]['entries']), 3)
        other = json.dumps({'filename': 'other.safetensors', 'disabled': [1, 2, 3]})
        self.assertEqual(len(loader.load(filename, True, other)[0]['entries']), 3)
        self.assertEqual(loader.load(filename, True, json.dumps({'filename': filename, 'disabled': [1, 2, 3]})), (None,))

        recipe = {'op': 'file', 'kind': 'asset', 'filename': filename, 'disabled_images': selection}
        preview = chain_reference({'op': 'add', 'pack': recipe, 'role': 'character'}, lambda kind, name: path)
        self.assertEqual([e['label'] for e in preview['groups'][0]['entries']], ['portrait', 'left hand'])

    def test_bundle_uses_original_entry_numbers_across_groups(self):
        refs = common.add_pack(h.pack(name='A', count=2), role='character')
        refs = common.add_pack(h.audio_pack(), refs, 'audio')
        refs = common.add_pack(h.pack(name='B', count=2), refs, 'character')
        filename = 'cast.references.safetensors'
        path = nodes.REFERENCES_ROOT / filename
        h.storage.save_references(refs, path)
        selection = json.dumps({'filename': filename, 'disabled': [1, 2, 3, 4]})
        selected, = nodes.BExplainsLoadRefPacksReferences().load(filename, selection)
        recipe = {'op': 'file', 'kind': 'bundle', 'filename': filename, 'disabled_images': selection}
        for value in (selected, chain_reference(recipe, lambda kind, name: path)):
            audio, character = value['groups']
            self.assertEqual(audio['entries'][0]['kind'], 'audio')
            self.assertEqual((character['name'], character['subject_id'], len(character['entries'])), ('B', 2, 1))
        self.assertEqual(selected['groups'][1]['entries'][0]['latent'].mean().item(), 1)
