from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from detector import detect, still_running


class WindowsDetection(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        src = self.root / 'sleep.cs'
        src.write_text('class Fake { static void Main(){System.Threading.Thread.Sleep(20000);} }')
        compiler = Path(os.environ['WINDIR']) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
        self.binary = src.with_suffix('.exe')
        subprocess.run([compiler, '/nologo', '/target:winexe', '/out:' + str(self.binary), src], check=True)

    def launch(self, name):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        if not path.exists():
            shutil.copyfile(self.binary, path)
        proc = subprocess.Popen([path])
        self.addCleanup(proc.wait)
        self.addCleanup(proc.terminate)
        return proc

    def test_native(self):
        selected = self.root / 'one/bin/clancy.exe'
        self.launch('one/bin/clancy.exe')
        self.launch('two/bin/native/clancy-game.exe')
        self.launch('one/bin/native/clancy-native.exe')
        native = 'one/bin/native/clancy-game.exe'
        game = self.launch(native)
        for path in [selected, self.root/'one/Clancy Launcher.exe', self.root/native]:
            found = detect(path)
            self.assertEqual([x.pid for x in found], [game.pid])
            self.assertTrue(still_running(found[0]))
        second = self.launch(native)
        self.assertEqual({x.pid for x in detect(selected)}, {game.pid, second.pid})
        for p in [game, second]:
            p.terminate()
            p.wait()
        self.assertFalse(still_running(found[0]))
        self.assertFalse(detect(selected))

    def test_legacy(self):
        for name in ['clancy', 'vodka']:
            exe = name + '.exe'
            game = self.launch(exe)
            self.assertEqual(detect(self.root/exe)[0].pid, game.pid)
            self.assertEqual(detect(self.root/(name+'-launcher.exe'))[0].pid, game.pid)

    def test_launcher(self):
        child = self.launch('build/bin/custom-game.exe')
        other = self.launch('elsewhere/big-game.exe')
        with patch('detector.visible_games', return_value={child.pid,other.pid}), patch('detector.psutil.Process.memory_info') as mem:
            mem.return_value.rss = 500 * 1024**2
            self.assertEqual([x.pid for x in detect(self.root/'build/Launcher.exe')], [child.pid])


if __name__ == '__main__':
    unittest.main()
