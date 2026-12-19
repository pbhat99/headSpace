import os
import re

dirPath = '/usr/people/'
fldr = '/Downloads/'
usr = os.listdir(dirPath)
rp = 'ServletController'
rg = re.compile(rp)
res = ''
for p in usr:
    if os.access(dirPath + p + fldr, os.R_OK):
        nm = os.listdir(dirPath + p + fldr)
        for d in nm:
            if rg.search(d):
                res = res + '\n' + dirPath + p + fldr + d
print (res)
