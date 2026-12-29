# 「更新資料.bat」會叫這支。它只負責說明，真正的工作在 更新.py
import os,subprocess,sys
H=os.path.dirname(os.path.abspath(__file__))
print('正在更新「大台北找房」的資料，大約要 20 分鐘。請不要關掉這個視窗。\n',flush=True)
r=subprocess.run([sys.executable,'-X','utf8',os.path.join(H,'更新.py'),*sys.argv[1:]],cwd=H).returncode
print('\n好了。請回到網頁按 F5。' if r==0 else '\n更新沒有成功。舊的資料還在，網頁還是可以用。')
sys.exit(r)
