# Just Checking It Was Done

[![make.fun bounty](https://make.fun/badge/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d.svg)](https://make.fun/bounty/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d)
[![rank](https://make.fun/badge/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d/Hasanrdp/makefun-u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d/rank.svg)](https://make.fun/bounty/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d)
[![reward](https://make.fun/badge/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d/Hasanrdp/makefun-u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d/reward.svg)](https://make.fun/bounty/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d)

Entry for the make.fun bounty **Caught Red-Pawed: The Guilty Dog Christmas
Picture Contest**: one funny picture of a dog caught red-handed beside a
ruined Christmas dinner, trying to look innocent.

The scene: the turkey is a picked-clean rib cage on its platter, the gravy
boat is overturned, peas and cranberry sauce are everywhere, and a trail of
gravy paw prints leads straight to the suspect. He has tucked in a napkin
bib (fork still in it), kept the paper crown from the cracker, and raised
one cranberry-red paw in a "stop, not me" gesture — while a drumstick
peeks out from behind his back, gravy forms a moustache under his nose, a
rosemary sprig sticks out of his teeth, and his own plate sits licked
clean and sparkling at his feet. His defence, in the caption banner:
"I WAS JUST CHECKING IT WAS DONE."

## Run

```sh
python3 main.py
```

Standard library only (no Pillow). The program rasterises flat poster-style
shapes at 2x, box-downsamples to 1024x1024, and writes a deterministic PNG
to `/output/entry.png` (or `./entry.png` when `/output` does not exist).
It asserts the exact output size (68,438 bytes) and SHA-256
(`54c8f0e443c8d3e232e3b4b35b71d3dac9f904b9c12b70dde66546dee2014419`)
before writing, so a changed picture fails loudly instead of shipping.

## License

MIT — see [LICENSE](LICENSE).
