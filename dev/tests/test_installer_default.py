from pathlib import Path
import unittest


class InstallerDefaultRegressionTests(unittest.TestCase):
    def test_distribution_does_not_discover_development_folder(self):
        source=(Path(__file__).resolve().parents[1]/'installer/pymenu_manager.iss').read_text(encoding='utf-8')
        self.assertNotIn('{src}',source.casefold())
        self.assertNotIn('LegacyDirectory',source)
        self.assertIn("{localappdata}\\Programs\\PyMenu Manager",source)

    def test_inno_cannot_restore_the_broken_directory_automatically(self):
        source=(Path(__file__).resolve().parents[1]/'installer/pymenu_manager.iss').read_text(encoding='utf-8')
        self.assertIn('UsePreviousAppDir=no',source)
        self.assertIn("PreviousVersion <> '4.3.7'",source)


if __name__=='__main__':unittest.main()
