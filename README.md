# scenegore's repo

A Sileo / Zebra source for [MusicStuff](https://github.com/scenegore/MusicStuff) and Minimum (iOS 16, rootless).

**Add it:** open <https://scenegore.github.io/repo/> on your iPhone and tap **Add to Sileo**, or add
`https://scenegore.github.io/repo/` in your package manager.

## Updating

Put the new `.deb` in `debs/`, add a changelog entry to `depictions/<package>/info.json`, then:

```sh
python3 update.py   # rewrites Packages*, Release and the depictions
git add -A && git commit -m "MusicStuff x.y.z" && git push
```
