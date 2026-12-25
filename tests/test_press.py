import test_isolated  # noqa: F401 (first, so nothing real is touched)
import unittest
from unittest.mock import MagicMock, patch

from dialogue import Dialogue
import extras
import press


def thing(name, kind="button", y=0):
    return name,kind,(10,y),MagicMock()


class PressTests(unittest.TestCase):
    def test_what_counts_as_a_request(self):
        for said, details in {"Click on sign in":("sign in",1,""),"press the save button":("save",1,"button"),"click the second sign in link":("sign in",2,"link"),"tick the remember me box":("remember me",1,"box")}.items():
            self.assertEqual(extras.request(said),("press_name",details),said)
        self.assertEqual(extras.request("what can I click?"),("press_list",()))
        for said in ("click","right click","double click","press enter","press control s","click here","click it","click the second video","press play"):
            self.assertNotEqual((extras.request(said) or ("",))[0],"press_name",said)

    def test_picks_the_closest_name(self):
        listing = [thing("Sign in with a key"),thing("Sign in"),thing("Create account","link"),thing("Sign in","link")]
        self.assertIs(press.pick("sign in",listing),listing[1])
        self.assertIs(press.pick("sign in",listing,2),listing[3])
        self.assertIs(press.pick("sign in",listing,1,"link"),listing[3])
        self.assertIs(press.pick("account",listing),listing[2])
        self.assertIsNone(press.pick("sign in",listing,5))
        self.assertIsNone(press.pick("cancel",listing))
        self.assertIsNone(press.pick("!",listing))

    def test_careful_buttons(self):
        with patch("press.things",return_value=[thing("Continue and pay now")]), patch("press._do",return_value="Pressed.") as done:
            self.assertIn("pay now",press.do_press_name("continue"))
            done.assert_not_called()
            self.assertEqual(press.do_press_name("continue",sure=True),"Pressed.")

    def test_asks_before_careful_ones(self):
        d = Dialogue()
        d.wake = False
        self.assertEqual(d.accept("click on pay now"),("say","Should I press pay now?"))
        self.assertEqual(d.accept("yes"),("extra",("press_name",("pay now",1,"",True))))
        self.assertEqual(d.accept("click on delete account")[0],"say")
        self.assertEqual(d.accept("no")[0],"say")
        self.assertEqual(d.accept("click on settings"),("extra",("press_name",("settings",1,""))))

    def test_trouble_is_said_plainly(self):
        with patch("press.things",side_effect=OSError):
            self.assertIn("didn't let me",press.do_press_name("save"))
            self.assertIn("don't see anything",press.do_press_list())
        with patch("press.things",return_value=[thing(f"Button {n}") for n in range(12)]):
            self.assertIn("2 more",press.do_press_list())
            self.assertIn("don't see",press.do_press_name("save"))


if __name__=="__main__":
    unittest.main()