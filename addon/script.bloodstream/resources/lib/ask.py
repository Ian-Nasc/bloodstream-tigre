"""One panel for all that is said and asked: a notice, a question, or a list to pick from."""
import xbmcgui

import settings


class _Ask(xbmcgui.WindowXMLDialog):
    def __init__(self, *_, title="", words="", options=(), at=0, **__):
        super().__init__()
        self.title, self.words, self.options, self.at, self.choice = title, words, options, at, -1
        # The list starts higher when there is nothing to read above it.
        self.list = 71 if words else 70

    def onInit(self):
        self.setProperty("title", self.title)
        self.setProperty("words", self.words)
        control = self.getControl(self.list)
        items = []
        for o in self.options:
            name, more = o if isinstance(o, tuple) else (o, "")
            items.append(xbmcgui.ListItem(name, more, offscreen=True))
        control.reset()
        control.addItems(items)
        control.selectItem(self.at)
        self.setFocusId(self.list)

    def onClick(self, id):
        self.choice = self.getControl(self.list).getSelectedPosition()
        self.close()


def ask(title, words="", options=("Entendi",), at=0):
    """The place of what was picked, or -1 when they went back."""
    window = _Ask("bloodstream-ask.xml", settings.HOME, "Default", "1080i", title=title, words=words, options=options, at=at)
    window.doModal()
    return window.choice
