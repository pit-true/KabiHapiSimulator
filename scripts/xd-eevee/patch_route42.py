"""Patch XD_Story_NX.py route 42 (S.S. Libra, upper room crate -> stairs to 2F) with the path surveyed on
2026-12-10. Apply ONLY while no macro is running (NXMC reloads the folder and kills the running macro).

Survey (survey.log, remote pad on the Wii):
- The macro's 0.5 s push never moves the crate (4 runs; frame == refs/libra42-P1.png). A ~1.2 s hold pushes
  it one cell. One cell from there (refs/libra42-P2.png) bridges the right platform's top row and the
  stair platform; one more (P3) is too far. Leaving the room resets the crates.
- Long stick holds make the hero run; running off the platform edge jumps down instead of stepping onto the
  crate. Cross in 0.2 s taps.
Usage: python patch_route42.py
"""
import os
import py_compile
import shutil
import time

P = r'C:\NX Macro Controller\Macro\Poke-Controller\XD_Story_NX.py'

OLD_START = '''        self.mashB_run(Direction.DOWN, 0.8)
        self.mashB_run(Direction.RIGHT, 0.7)
        self.mashB_run(Direction.UP, 1.3)
        self.save_judge_frame("dbg42-up")'''
OLD_END = '''        else:
            self.save_judge_frame("timeout")
            return False
        return self.story42_after_stairs()
'''
NEW = '''        # 2026-12-10 Wii survey (scripts/xd-eevee/patch_route42.py): push the crate to P2, climb the right
        # platform, hug the railing, cross the crate in short taps, take the stairs.
        if not self.libra42_crate_to_p2(): return False
        self.press(Direction.DOWN, duration=1.3, wait=0.4)
        self.press(Direction.RIGHT, duration=0.7, wait=0.4)
        self.press(Direction.RIGHT, duration=0.5, wait=0.4)   # clamp to the wall-side column
        self.press(Direction.UP, duration=1.5, wait=0.4)      # stops under the pipe (wall column) or at the railing
        self.press(Direction.LEFT, duration=0.3, wait=0.4)
        self.press(Direction.UP, duration=0.6, wait=0.4)      # top row, left column, against the railing
        self.save_judge_frame("dbg42-railing")
        for i in range(4):self.press(Direction.LEFT, duration=0.2, wait=0.4)   # taps: a long hold runs and jumps down
        self.press(Direction.LEFT, duration=0.15, wait=0.4)
        self.save_judge_frame("dbg42-onblock")
        for k,adj in enumerate([None,(Direction.RIGHT,0.15),(Direction.LEFT,0.3),(Direction.RIGHT,0.45)]):
            if adj:
                for i in range(2):self.press(Button.B, wait=0.5)
                self.press(Direction.DOWN, duration=0.15, wait=0.3)
                self.press(adj[0], duration=adj[1], wait=0.4)
            self.walk_into_exit(Direction.UP, 1.0)
            self.jprint("2階へ移動")
            if self.operation_check(Button.A, quiet=True): break
        else:
            self.save_judge_frame("timeout")
            return False
        return self.story42_after_stairs()

    def libra42_crate_pos(self):
        """Classify the frame (hero just below the crate) against the surveyed crate positions."""
        import cv2, numpy as np
        d=os.path.join(os.environ['LOCALAPPDATA'],'XD-Eevee','refs')
        def gray(f): return cv2.resize(cv2.cvtColor(f,cv2.COLOR_BGR2GRAY),(160,90)).astype(np.float32).ravel()
        v=gray(self.camera.readFrame())
        best,score=None,-1.0
        for n in ('P1','P2','P3'):
            r=gray(cv2.imdecode(np.fromfile(os.path.join(d,f'libra42-{n}.png'),np.uint8),cv2.IMREAD_COLOR))
            c=float(np.corrcoef(v,r)[0,1])
            if c>score: best,score=n,c
        self.jprint(f"木箱の位置: {best} ({score:.2f})")
        return best if score>=0.8 else None

    def libra42_crate_to_p2(self):
        for k in range(3):
            pos=self.libra42_crate_pos()
            if pos=='P2': return True
            if pos!='P1': break
            self.press(Direction.UP, duration=1.2, wait=0.8)   # one cell per ~1.2 s hold
        self.save_judge_frame("timeout")
        self.jprint("木箱をP2に置けませんでした")
        return False
'''


def main():
    s = open(P, encoding='utf-8').read()
    i, j = s.index(OLD_START), s.index(OLD_END)
    assert s.count(OLD_START) == 1 and s.count(OLD_END) == 1 and i < j
    backup = os.path.join(os.environ['LOCALAPPDATA'], 'XD-Eevee', 'XD_Story_NX.before-route42-survey.py')
    shutil.copy(P, backup)
    s = s[:i] + NEW + s[j + len(OLD_END):]
    open(P, 'w', encoding='utf-8').write(s)
    py_compile.compile(P, doraise=True)
    print('patched; backup', backup)


if __name__ == '__main__':
    main()
