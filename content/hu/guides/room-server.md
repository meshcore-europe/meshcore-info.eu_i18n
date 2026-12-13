---
title: Room server beállítása
lead: A room server a környéked üzenőfala. Aki épp hatótávon kívül volt, később belép, és megkapja a lemaradt bejegyzéseket.
description: 'MeshCore room server beállítása: flasheld, állítsd be az előbeállítást, a nevet és a jelszavakat, tedd olyan helyre, ahol a mesh eléri, és lépj be az alkalmazásból. A 1.19.0-s firmware alapján ellenőrizve.'
# Fixed a translation? Set status: human below, or the next change to the English page can overwrite your fix.
translation:
  status: ai
  source_hash: '00000000'
  seeded: '2026-12-13'
  fields: {title: 'f009824a', lead: 'fee6ea65', description: '64bad31d'}
  sections: ['e445de0c', 'd5a2ba81', 'a2cac539', '', 'a7e43b6c', '90136e6c']
  blocks: ['83a99ea7', '2a59dfc9', 'ea00d951', '7e664843', '8d420aad', '5af18a4f', 'e0312c5c', '', '', '', '', '', '', '', '3b844705', 'a414b40c', 'd4b15a52', '3710550c', '280cac91', '6483d354', '74b9da73']
---

Ez az oldal a MeshCore 1.19.0-s firmware-ét követi.

Egy csatornaüzenetet csak azok kapnak meg, akik abban a pillanatban hatótávon
belül vannak. A room server megőrzi a bejegyzéseket. Amikor belépsz, elküldi
neked a lemaradtakat, legfeljebb az utolsó 32-t. Egy helyi csoport például
bejelentésekre és találkozók jegyzeteire használja.

## Amit előre tudnod kell {#limits}

- **A bejegyzéseket csak a memóriájában tárolja.** Újraindításkor vagy
  áramszünetkor elvesznek. Adj neki stabil tápellátást.
- **Nem továbbít üzeneteket.** Ehhez tegyél egy [átjátszót](/repeater-guide/)
  egy külön panelre.
- **Egy bejegyzés legfeljebb 151 bájt**, valamivel kevesebb egy SMS-nél.

## 1. Flasheld {#flash}

Bármelyik panel megfelel az [eszközök oldaláról](/devices/), amelynél szerepel
a room server. Nyisd meg a [flashelőt](/firmware/flasher/), válaszd ki a
paneledet, majd a **Room server** lehetőséget.

A MeshCore firmware LoRa paneleken fut, Raspberry Pi számítógépen nem.
A forráskódban van room server változat a Raspberry Pi Pico W-hez is. Ez egy
kis mikrovezérlős panel.

## 2. Set it up over USB {#setup}

Keep the board on the USB cable. Open the [serial console](/firmware/console/)
in Chrome or Edge, and type these commands:

| What | Command |
| --- | --- |
| Your area's preset | `set radio <freq>,<bw>,<sf>,<cr>` |
| Its name | `set name <name>` |
| Admin password | `password <new password>` |
| Password to join | `set guest.password <password>` |
| Its position, optional | `set lat <lat>` and `set lon <lon>` |
| Restart | `reboot` |

[Recommended settings](/guides/settings/) lists the preset values per area.
Without the right preset, the room server does not hear the mesh.

**Change the admin password.** It starts as `password`, and anyone who logs in
with it becomes an admin. Since 1.19 it has to differ from the password to
join.

**Pick the password to join.** Most builds start with `hello`; `get
guest.password` shows yours. Everyone who knows it can read and post. Share it
with the people you want in the room.

**Let others read without a password**, if you want: `set allow.read.only on`
lets anyone in to read, but not to post. It is off by default, so a wrong password
gets no answer.

## 3. Helyezd el {#place}

Tedd olyan helyre, ahol a mesh egyik átjátszója hallja. 47 óránként küld egy
flood advertet, így mások felvehetik. Elhelyezés után írd be egyszer az
`advert` parancsot, hogy senkinek ne kelljen ennyit várnia.

## 4. Belépés az alkalmazásból {#login}

1. Keresd meg a room servert a kapcsolataid között. Akkor jelenik meg, amikor
   az advertje eljutott hozzád.
2. Nyisd meg, és lépj be a belépési jelszóval.
3. A lemaradt bejegyzések egyenként érkeznek meg. Bejegyzést úgy írsz, mint egy
   üzenetet egy csetben.

Az admin jelszóval a beállításaihoz is hozzáférsz. Ekkor rádión keresztül
kezeled, ugyanazokkal a parancsokkal, mint USB-n. Néhány parancs csak USB-n
működik, például a `set freq` és az `erase`.

A `room.post <text>` paranccsal maga a room server tesz közzé egy üzenetet,
például egy bejelentést.

Minden parancsot megtalálsz a [CLI-parancsok](/guides/cli/) oldalon, azzal
együtt, hogy mit csinál, és mi a kezdőértéke.
