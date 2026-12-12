"""B-roll library: tags from names, which files get indexed, notes surviving rescans, finding by topic."""
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from studio import broll


class TagTests(unittest.TestCase):
    def test_dates_numbers_and_ids_are_not_tags(self):
        self.assertEqual(broll.words_of('WhatsApp Video 2025-07-16 at 06.56.07_231934d0'), [])
        self.assertEqual(broll.words_of('2026-02-23 12-05-44(1)'), [])

    def test_names_become_words(self):
        self.assertEqual(broll.words_of("Are We Getting Weak Writing Part 2"), ['are', 'we', 'getting', 'weak', 'writing'])
        self.assertEqual(broll.words_of("Zeph's Crew"), ['zeph', 'crew'])

    def test_tags_come_from_folders_then_the_name(self):
        root = Path('C:/Videos')
        path = root / 'Content Creation' / 'Writing' / 'Cold Shower.mp4'
        self.assertEqual(broll.tags_for(path, root), ['content', 'creation', 'writing', 'cold', 'shower'])

    def test_finished_edits_are_past_videos(self):
        root = Path('C:/Videos')
        path = root / '2026-12-07 19-32-53 - edits' / 'Building Unies.mp4'
        self.assertIn('past video', broll.tags_for(path, root))


    def test_the_b_roll_folder_marks_curated_footage(self):
        root = Path('C:/Videos')
        self.assertEqual(broll.tags_for(root / 'B-roll' / 'Gaming' / 'clip.mp4', root), ['gaming', 'clip', 'b-roll'])


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='broll-footage-'))
        library = Path(tempfile.mkdtemp(prefix='broll-index-'))
        self.patches = [mock.patch.object(broll, 'LIBRARY', library),
                        mock.patch.object(broll.media, 'probe', side_effect=self.fake_probe),
                        mock.patch.object(broll.frames, 'overview', side_effect=lambda *a, **k: str(a[2]))]
        for patch in self.patches:
            patch.start()

    def tearDown(self):
        for patch in self.patches:
            patch.stop()

    @staticmethod
    def fake_probe(path):
        return {'duration': 120.0, 'has_video': True, 'has_audio': True, 'width': 1920, 'height': 1080}

    def make(self, relative, content=b'video', age=3600):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        old = time.time() - age
        os.utime(path, (old, old))
        return path

    def scan(self):
        return broll.scan([self.root], log=lambda line: None)

    def test_new_files_are_indexed_with_tags(self):
        self.make('Feedbacks/Cold Shower.mp4')
        result = self.scan()
        self.assertEqual(len(result['added']), 1)
        entry = next(iter(broll.load()['files'].values()))
        self.assertEqual(entry['tags'], ['feedbacks', 'cold', 'shower'])
        self.assertEqual(entry['folder'], 'Feedbacks')

    def test_a_file_still_recording_is_skipped(self):
        self.make('2026-12-12 15-13-40.mp4', age=30)
        result = self.scan()
        self.assertEqual(result['added'], [])
        self.assertEqual(len(result['skipped_still_recording']), 1)

    def test_other_files_and_working_folders_are_skipped(self):
        self.make('notes.txt')
        self.make('project/renders/youtube.mp4')
        self.assertEqual(self.scan()['added'], [])

    def test_notes_survive_a_rescan(self):
        self.make('Writing/Are We Getting Weak Part 3.mp4')
        self.scan()
        fid = next(iter(broll.load()['files']))
        broll.note(fid, description='Typing the essay at night, screen and hands', tags=['essay', 'night'])
        result = self.scan()
        self.assertEqual(result['added'], [])
        entry = broll.load()['files'][fid]
        self.assertEqual(entry['description'], 'Typing the essay at night, screen and hands')
        self.assertIn('essay', entry['tags'])

    def test_a_moved_file_keeps_its_notes(self):
        path = self.make('Inbox/clip.mp4', content=b'same bytes')
        self.scan()
        fid = next(iter(broll.load()['files']))
        broll.note(fid, description='Gym at dawn')
        target = self.root / 'Gym' / 'clip.mp4'
        target.parent.mkdir()
        path.rename(target)
        result = self.scan()
        entry = broll.load()['files'][fid]
        self.assertEqual(result['moved'], [str(target)])
        self.assertEqual((entry['path'], entry['description']), (str(target), 'Gym at dawn'))

    def test_a_renamed_folder_rebuilds_path_tags_and_keeps_notes(self):
        self.make('Creative Process/Writing/essay.mp4', content=b'renamed')
        self.scan()
        fid = next(iter(broll.load()['files']))
        broll.note(fid, description='Writing the essay', tags=['lazy brain'])
        (self.root / 'Creative Process').rename(self.root / 'Content Creation')
        self.scan()
        entry = broll.load()['files'][fid]
        self.assertEqual(entry['tags'], ['content', 'creation', 'writing', 'essay', 'lazy brain'])
        self.assertEqual(entry['description'], 'Writing the essay')

    def test_renaming_the_root_folder_keeps_notes(self):
        # the root itself is renamed between scans (Creative Process -> Content Creation)
        self.make('Creative Process/TimeLaps/desk.mp4', content=b'desk')
        broll.scan([self.root / 'Creative Process'], log=lambda line: None)
        fid = next(iter(broll.load()['files']))
        broll.note(fid, description='Working at the desk; struggle at 39:00', tags=['struggle'])
        (self.root / 'Creative Process').rename(self.root / 'Content Creation')
        result = broll.scan([self.root / 'Content Creation'], log=lambda line: None)
        entry = broll.load()['files'][fid]
        self.assertEqual((result['added'], result['dropped_outside_roots']), ([], []))
        self.assertEqual(entry['description'], 'Working at the desk; struggle at 39:00')
        self.assertEqual(entry['tags'], ['timelaps', 'desk', 'struggle'])

    def test_files_outside_the_roots_are_dropped(self):
        self.make('Content Creation/Writing/essay.mp4', content=b'a')
        self.make('raw OBS recording.mp4', content=b'b')
        self.scan()
        self.assertEqual(len(broll.load()['files']), 2)
        result = broll.scan([self.root / 'Content Creation'], log=lambda line: None)
        self.assertEqual(len(result['dropped_outside_roots']), 1)
        self.assertEqual([Path(e['path']).name for e in broll.load()['files'].values()], ['essay.mp4'])

    def test_the_default_root_is_content_creation(self):
        self.assertEqual(broll.default_roots()[0].parts[-2:], ('Videos', 'Content Creation'))

    def test_a_deleted_file_is_marked_missing_and_not_found(self):
        path = self.make('Gym/workout.mp4')
        self.scan()
        path.unlink()
        self.assertEqual(len(self.scan()['missing']), 1)
        self.assertEqual(broll.find('workout'), [])

    def test_find_ranks_tags_and_descriptions_and_hides_private(self):
        self.make('Feedbacks/Cold Shower.mp4', content=b'a')
        self.make('Content Creation/Writing/Goodbye Post Writing.mp4', content=b'b')
        self.make('Content Creation/Producer/demo.mp4', content=b'c')
        self.scan()
        files = broll.load()['files']
        ids = {Path(e['path']).stem: fid for fid, e in files.items()}
        broll.note(ids['demo'], description='Producer app demo on screen')
        self.assertEqual(broll.find('cold shower')[0]['id'], ids['Cold Shower'])
        self.assertEqual(broll.find('writing')[0]['id'], ids['Goodbye Post Writing'])
        self.assertEqual(broll.find('app demo')[0]['id'], ids['demo'])
        broll.note(ids['Cold Shower'], private=True)
        self.assertEqual(broll.find('cold shower'), [])
        self.assertEqual(broll.find('cold shower', include_private=True)[0]['id'], ids['Cold Shower'])

    def test_b_roll_folder_ranks_first(self):
        self.make('Content Creation/Gaming session.mp4', content=b'a')
        self.make('B-roll/Gaming/couch gaming.mp4', content=b'b')
        self.scan()
        self.assertIn('B-roll', broll.find('gaming')[0]['path'])

    def test_partial_words_match(self):
        self.make('Content Creation/Writing/essay.mp4')
        self.scan()
        self.assertEqual(len(broll.find('writer')), 0)
        self.assertEqual(len(broll.find('writings')), 1)


if __name__ == '__main__':
    unittest.main()
