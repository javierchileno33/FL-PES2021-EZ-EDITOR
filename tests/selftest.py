"""Automated verification suite for PES 2021 Editor AIo (strictly on temporary copies)."""

import os
import shutil
import struct
import sys
import tempfile
import zlib

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from pes21editor.config import AppConfig
from pes21editor.core import ftex, team_io
from pes21editor.core.editfile import EditFile
from pes21editor.core.kit_preview import render_front_back
from pes21editor.core.pesdb import PesDatabase
from pes21editor.core.session import EditorSession


def test_ftex_roundtrip() -> None:
    img = Image.new("RGBA", (64, 64), (30, 144, 255, 255))
    blob = ftex.from_image(img)
    assert struct.unpack_from("<f", blob, 4)[0] < 2.035 and blob[8] == 4, "kits must be v2.03 DXT5"
    assert blob[16] == 5, blob[16]  # 64, 32, 16, 8, 4
    # every mip must decode to its own size
    for n in range(blob[16]):
        off, size, packed, idx, _, chunks = struct.unpack_from("<IIIBBH", blob, 64 + 16 * n)
        got = b""
        for c in range(chunks):
            cs, ds, co = struct.unpack_from("<HHI", blob, off + 8 * c)
            raw = blob[off + co:off + co + cs]
            got += raw if cs == ds else zlib.decompress(raw)
        assert idx == n and len(got) == size == max(16, (64 >> n) ** 2), (n, size)
    assert off + packed == len(blob)
    odd = ftex.from_image(Image.new("RGBA", (301, 150), (9, 9, 9, 255)))
    assert ftex.to_image(odd).size == (304, 152)
    # the uncompressed kind older versions wrote is recognised and rebuilt; the rest is left alone
    raw = zlib.compress(Image.new("RGBA", (64, 64), (210, 45, 30, 255)).tobytes("raw", "BGRA"))
    old = bytearray(64)
    struct.pack_into("<4sfHHHHB", old, 0, b"FTEX", 2.04, 0, 64, 64, 1, 1)
    old = bytes(old) + struct.pack("<IIIBBH", 80, 64 * 64 * 4, 8 + len(raw), 0, 0, 1)
    old += struct.pack("<HHI", len(raw), 64 * 64 * 4, 8) + raw
    assert ftex.is_unsafe_kit(old) and not ftex.is_unsafe_kit(ftex.safe_kit(old))
    assert all(abs(a - b) <= 8 for a, b in zip(ftex.to_image(ftex.safe_kit(old)).getpixel((9, 9)), (210, 45, 30, 255)))
    assert ftex.safe_kit(blob) is blob
    dec = ftex.to_image(blob)
    assert dec.size == (64, 64), dec.size
    assert all(abs(a - b) <= 8 for a, b in zip(dec.getpixel((0, 0)), (30, 144, 255, 255)))
    print("[OK] FTEX round-trip")


def test_fl27_core_roundtrip() -> None:
    cfg = AppConfig.load()
    prof = cfg.get_profile("fl2027")
    assert prof.is_configured(), "FL 2027 not detected"

    tmp = tempfile.mkdtemp(prefix="pes21editor_test_")
    try:
        sess = EditorSession(prof)
        db = sess.db
        assert len(db.teams) > 500
        assert len(db.players) > 10000
        assert len(db.competitions) > 20

        # Verify leagues & confederations are cleanly classified and never Korean
        assert db.competitions[23].is_league and "Liga" in db.competitions[23].display_name("es")
        assert db.competitions[22].is_league and "Liga" in db.competitions[22].display_name("es")
        assert db.competitions[15].is_league is False  # FA Cup is a cup, not a league
        assert db.team_comp.get(101) == 9  # Arsenal -> Premier League (not Champions League/FA Cup)
        assert db.competitions[28].is_national_group
        assert "Europa" in db.competitions[28].display_name("es")
        assert "Europe" in db.competitions[28].display_name("en")
        print("[OK] League classification & ES/EN confederation names (zero Korean)")

        # Verify Arsenal Starting XI has real lineup (1 GK at slot 0, defenders, mids, forwards — not 3 GKs!)
        ars_xi = db.team_squads[101][:11]
        ars_pos = [db.players[a.player_id].pos_str for a in ars_xi]
        assert ars_pos[0] == "GK", ars_pos
        assert ars_pos.count("GK") == 1, ars_pos
        assert ars_xi[0].shirt_num == 1, ars_xi[0].shirt_num
        print("[OK] Real Game Plan Starting XI & shirt numbers verified:", ars_pos)

        # 1. Edit team + player + squad + league swap -> write to temp livecpk
        tid = 101 if 101 in db.teams else next(iter(db.teams))
        other_tid = 108 if 108 in db.teams and 108 != tid else next(t for t in db.teams if t != tid)
        t = db.teams[tid]
        t.name = "Test FC 2027"
        t.short_name = "TST"
        t.stadium_id = 7
        sess.mark_team_modified(tid)

        squad = db.team_squads[tid]
        pid = squad[0].player_id
        p = db.players[pid]
        p.name = "Jugador Prueba"
        p.shirt_name = "PRUEBA"
        p.age = 24
        p.abil[0] = 95
        p.skill[0] = not p.skill[0]
        want_skill0 = p.skill[0]
        sess.mark_player_modified(pid)

        db.set_shirt_number(tid, pid, 77)
        sess.mark_squad_modified(tid)
        db.swap_clubs(tid, other_tid)

        # Modify formation coordinates & role for slot 10 (CF -> SS, depth=41, width=55)
        fslots = sess.team_formation(tid, 0)
        fslots[10].role = 11  # SS
        fslots[10].depth = 41
        fslots[10].width = 55
        sess.update_formation(tid, 0, fslots)

        # Rename competition, create new team, create new league, export/import player & team
        db.rename_competition(9, "Premier League Test")
        new_team = db.create_new_team(tid, "Nuevo Club 2027", "NC2", target_comp_id=9)
        assert new_team.id in db.teams and new_team.id in db.comp_teams[9]
        new_league = db.create_new_league(
            "Liga Uruguaya Test",
            "URUGUAY_D1_LEAGUE",
            conf=4,
            template_cid=23,
            team_ids=[new_team.id],
            remove_from_other_league=False,
        )
        assert new_league.id in db.competitions and new_team.id in db.comp_teams[new_league.id]
        # Verify existing England D1 <-> D2 link reads cleanly, then link our new league as D2 below Chile (23)
        assert db.get_promotion_relegation(9) == (None, 66)
        assert db.get_promotion_relegation(66) == (9, None)
        assert db.link_promotion_relegation(23, new_league.id)
        # a lower division loses its continental confederation (no Libertadores places)
        assert db.competitions[new_league.id].conf == 0 and (db.competitions[new_league.id].raw[6] & 0x0F) == 0
        new_cup = db.create_domestic_cup("Copa Uruguay Test", "URUGUAY_D1_CUP", new_league.id)
        assert new_cup.id in db.competitions and new_team.id in db.comp_teams[new_cup.id]

        p_exp = os.path.join(tmp, "test.fl27player")
        team_io.export_player(p, p_exp)
        assert os.path.isfile(p_exp)
        t_exp = os.path.join(tmp, "test.fl27team")
        team_io.export_team(sess, tid, t_exp)
        assert os.path.isfile(t_exp)

        out_live = os.path.join(tmp, "livecpk_out")
        written = sess.save_livecpk(out_root=out_live, register_sider=False)
        assert len(written) == 8, written

        # Copy non-written tables (Country, Stadium) into temp pesdb and reload
        out_pesdb = os.path.join(out_live, "common", "etc", "pesdb")
        for tbl in ("Country", "Stadium"):
            dst = os.path.join(out_pesdb, f"{tbl}.bin")
            if not os.path.exists(dst):
                raw_tbl = sess.game_files.read(f"common/etc/pesdb/{tbl}.bin")
                if raw_tbl:
                    with open(dst, "wb") as fh:
                        fh.write(raw_tbl)

        db2 = PesDatabase(out_pesdb)
        assert db2.teams[tid].name == "Test FC 2027"
        assert db2.teams[tid].short_name == "TST"
        assert db2.teams[tid].stadium_id == 7
        assert db2.teams[new_team.id].name == "Nuevo Club 2027"
        assert db2.competitions[9].name_en == "Premier League Test"
        assert new_league.id in db2.competitions
        assert db2.competitions[new_league.id].name_en == "Liga Uruguaya Test"
        assert db2.competitions[new_league.id].is_league
        assert new_team.id in db2.comp_teams[new_league.id]
        assert db2.get_promotion_relegation(23) == (None, new_league.id)
        assert db2.get_promotion_relegation(new_league.id) == (23, None)
        assert new_cup.id in db2.competitions and db2.competitions[new_cup.id].name_en == "Copa Uruguay Test"
        assert new_team.id in db2.comp_teams[new_cup.id]
        # Verify delete_team and delete_competition cleanly remove records & links
        assert db2.delete_team(new_team.id) and new_team.id not in db2.teams
        assert db2.delete_competition(new_cup.id) and new_cup.id not in db2.competitions
        assert db2.delete_competition(new_league.id) and new_league.id not in db2.competitions
        assert db2.get_promotion_relegation(23) == (None, None)
        assert db2.players[pid].name == "Jugador Prueba"
        assert db2.players[pid].shirt_name == "PRUEBA"
        assert db2.players[pid].age == 24
        assert db2.players[pid].abil[0] == 95
        assert db2.players[pid].skill[0] == want_skill0
        assert any(a.player_id == pid and a.shirt_num == 77 for a in db2.team_squads[tid])
        f2 = db2.team_formation(tid, 0)
        assert f2[10].role == 11 and f2[10].depth == 41 and f2[10].width == 55
        print("[OK] pesdb livecpk round-trip (all 7 tables including CompetitionRegulation, Tactics & NewTeam)")

        # Competition logo (emblemLc) read + import/restore on temp livecpk
        ucl_logo = sess.game_files.read_comp_logo(2)
        assert ucl_logo and len(ucl_logo) > 100
        tmp_png = os.path.join(tmp, "logo_src.png")
        Image.new("RGBA", (128, 128), (20, 90, 200, 255)).save(tmp_png, "PNG")
        w_emb = team_io.import_team_emblem(out_live, tid, tmp_png)
        assert len(w_emb) == 6
        w_clogo = team_io.import_comp_logo(out_live, 2, tmp_png)
        assert len(w_clogo) == 6
        assert len(team_io.restore_team_emblem(out_live, tid)) == 6
        assert len(team_io.restore_comp_logo(out_live, 2)) == 6
        print("[OK] Competition logo (emblemLc) + team emblem import/restore")

        # 2. EDIT00000000 round-trip on temp copy
        if sess.edit_file is not None:
            tmp_edit = os.path.join(tmp, "EDIT00000000")
            shutil.copy2(prof.edit_file, tmp_edit)
            orig_size = os.path.getsize(tmp_edit)
            saved_edit = sess.save_edit_file(dst_path=tmp_edit)
            assert os.path.getsize(saved_edit) == orig_size
            with open(prof.key_file, "rb") as fh:
                key_blob = fh.read()
            ef2 = EditFile(saved_edit, key_blob)
            # player data goes to Player.bin (checked above), never to the option file
            assert pid not in ef2.player_slots and not ef2.misplaced_player_slots(db.players)
            if tid in ef2.teams:
                assert ef2.teams[tid][0] == "Test FC 2027"
            if tid in ef2.gp_formations:
                gp_f = ef2.gp_formations[tid][0]
                assert gp_f[10].role == 11 and gp_f[10].depth == 41 and gp_f[10].width == 55
            print("[OK] EDIT00000000 decrypt -> edit -> re-encrypt round-trip (including Game Plan)")

        # 3. Crest & Kit export + replace to temp livecpk
        crest = sess.game_files.read_crest(tid)
        assert crest and len(crest) > 100
        kits = sess.kits.list_kits(tid)
        assert len(kits) > 0
        kit_img = sess.kits.load_image(kits[0])
        card = render_front_back(kit_img, "es")
        assert card.size == (680, 476)
        png_out = os.path.join(tmp, "kit.png")
        sess.kits.export_png(kits[0], png_out)
        assert os.path.isfile(png_out)
        sess.kits.output_livecpk_dir = out_live
        replaced = sess.kits.replace_texture_from_png(kits[0], png_out)
        assert os.path.isfile(replaced)
        dec_kit = ftex.to_image(open(replaced, "rb").read())
        assert dec_kit.size[0] >= 512
        print("[OK] Crest + Kit 2D Front/Back render + export & FTEX replace")

    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_uniparam_kit_registration():
    """UniformParameter.bin/UniColor.bin round-trip + registering a new club (temp dirs only)."""
    import struct
    import types

    from pes21editor.core import kitreg, uniparam

    assert uniparam.kit_key(71582) == (6046, "6046_ACL_")
    assert uniparam.kit_key(101) == (101, "101_DEF_")
    assert uniparam.entry_name(71590, "1st_realUni") == "6054_ACL_1st_realUni.bin"

    tmpl = bytearray(120)
    tmpl[0:4] = b"\x01\x90\x3e\x01"
    tmpl[4:10] = bytes([0xC0, 0x30, 0x31, 0xD7, 0xD7, 0xD7])
    tmpl = uniparam.with_textures(bytes(tmpl), ["u0101p1", "u0101p1_back", "", "u0101p1_leg", "u0101p1_name"])
    up = uniparam.UniformParameter(
        [("101_DEF_1st_realUni.bin", tmpl), ("101_DEF_2nd_realUni.bin", tmpl), ("101_DEF_GK1st_realUni.bin", tmpl)],
        prefix=b"\x00\x01\x01",
    )
    data = up.build()
    assert data[3:8] == b"WESYS"
    up2 = uniparam.UniformParameter.parse(data)
    assert up2.items == up.items and up2.prefix == b"\x00\x01\x01"
    assert uniparam.UniformParameter.parse(uniparam.UniformParameter(up.items).build()).items == up.items

    uc_rec = struct.pack("<IB", 101, 1) + b"\x00\x00" + bytes(6) + (b"\x00\x00" + b"\xff" * 6) * 9
    assert len(uc_rec) == uniparam.UC_REC

    with tempfile.TemporaryDirectory() as td:
        game = {uniparam.UNIPARAM_PATH: data, uniparam.UNICOLOR_PATH: uc_rec}
        gf = types.SimpleNamespace(read=lambda inner: game.get(inner))
        sess = types.SimpleNamespace(output_livecpk_dir=os.path.join(td, "FLOTPE"), game_files=gf)
        kit = Image.new("RGBA", (256, 256), (200, 20, 30, 255))
        slots = {
            "p1": {"u71582p1.ftex": ftex.from_image(kit), "u71582p1_back.ftex": ftex.from_image(kit)},
            "g1": {"u71582g1.ftex": ftex.from_image(kit)},
            "p2": {"u71582p2.ftex": ftex.from_image(kit)},
        }
        kitreg.write_club_kits(sess, 71582, slots)
        # second club: must keep the first one's entries (reads our own livecpk copy first)
        kitreg.write_club_kits(sess, 71590, {"p1": {"x.ftex": ftex.from_image(kit)}})

        out = os.path.join(sess.output_livecpk_dir, *uniparam.UNIPARAM_PATH.split("/"))
        with open(out, "rb") as fh:
            got = uniparam.UniformParameter.parse(fh.read())
        names = [n for n, _ in got.items]
        assert names[:3] == [n for n, _ in up.items]
        assert names[3:6] == ["6046_ACL_1st_realUni.bin", "6046_ACL_2nd_realUni.bin", "6046_ACL_GK1st_realUni.bin"], names
        assert names[6:] == ["6054_ACL_1st_realUni.bin"], names
        b = got.get("6046_ACL_1st_realUni.bin")
        assert b[40:48] == b"u71582p1" and b[56:66] == b"u71582p1_b"
        assert uniparam.colours_of(b)[0][0] > 150  # painted red from the texture
        loose = os.path.join(sess.output_livecpk_dir, *uniparam.loose_path(71582, "1st_realUni").split("/"))
        assert os.path.isfile(loose) and "6046" in loose
        with open(os.path.join(sess.output_livecpk_dir, *uniparam.UNICOLOR_PATH.split("/")), "rb") as fh:
            uc = uniparam.UniColor.parse(fh.read())
        assert sorted(uc.recs) == [101, 71582, 71590] and uc.recs[71582][4] == 3
        assert kitreg.is_registered(sess, 71582) and not kitreg.is_registered(sess, 71583)
        # new club cloned from 101 (no Kitserver folder): gets 101's definitions under its engine name
        sess.kits = types.SimpleNamespace(sider_map={}, refresh_sider_map=lambda: None)
        kitreg.clone_team_kits(sess, 101, 71583)
        with open(out, "rb") as fh:
            got = uniparam.UniformParameter.parse(fh.read())
        assert got.get("6047_ACL_1st_realUni.bin") == tmpl and got.get("6047_ACL_GK1st_realUni.bin") == tmpl
        assert kitreg.is_registered(sess, 71583)
        # the other tool (sibling livecpk folder) sees and keeps these clubs; both copies end identical
        sess2 = types.SimpleNamespace(
            output_livecpk_dir=os.path.join(td, "PES21EditorAIo"), game_files=gf, kits=sess.kits
        )
        kitreg.clone_team_kits(sess2, 101, 71584)
        out2 = os.path.join(sess2.output_livecpk_dir, *uniparam.UNIPARAM_PATH.split("/"))
        with open(out, "rb") as f1, open(out2, "rb") as f2:
            a, b2 = f1.read(), f2.read()
        assert a == b2
        names = uniparam.UniformParameter.parse(a).names()
        assert {"6046_ACL_1st_realUni.bin", "6047_ACL_1st_realUni.bin", "6048_ACL_1st_realUni.bin"} <= names
    print("[OK] UniformParameter.bin / UniColor.bin kit registration")


def test_gui_offscreen() -> None:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication
    from pes21editor.ui.kits_dialog import GameKitsDialog
    from pes21editor.ui.main_window import MainWindow
    from pes21editor.ui.new_league_dialog import NewLeagueDialog
    from pes21editor.ui.new_team_dialog import NewTeamDialog
    from pes21editor.ui.player_dialog import PlayerDialog
    from pes21editor.ui.selection_dialog import SelectionDialog
    from pes21editor.ui.selector import GameSelectorDialog
    from pes21editor.ui.settings_dialog import SettingsDialog
    from pes21editor.ui.squad_dialog import SquadDialog

    app = QApplication.instance() or QApplication([])
    cfg = AppConfig.load()
    prof = cfg.get_profile("fl2027")
    sess = EditorSession(prof)

    sel = GameSelectorDialog(cfg)
    sel.close()

    win = MainWindow(cfg, sess)
    assert win.tabs.count() == 3
    # Verify top-level menu bar order: File, Create, Tools, Help
    top_menus = [a.text().replace("&", "") for a in win.menuBar().actions() if a.menu()]
    assert top_menus == ["File", "Create", "Tools", "Help"], top_menus
    file_acts = [a.text().replace("&&", "&") for a in win.menuBar().actions()[0].menu().actions() if not a.isSeparator()]
    assert file_acts[0] == "Open / Switch game..." and file_acts[1] == "Game & Sider folders (Settings)...", file_acts
    create_acts = [a.text() for a in win.menuBar().actions()[1].menu().actions() if not a.isSeparator()]
    assert create_acts == ["Create new club...", "Create new league..."], create_acts
    tools_submenus = [a.text().replace("&&", "&") for a in win.menuBar().actions()[2].menu().actions() if a.menu()]
    assert "Match rules" not in tools_submenus, tools_submenus

    # Verify internal ML dummy/default teams (140, 2469, 2696, 4971, 5129) are hidden from UI lists
    # while remaining intact in db.teams for lossless Team.bin saving, and Classics are grouped together
    for internal_id in (140, 2469, 2696, 4971, 5129):
        assert internal_id in sess.db.teams
        assert internal_id not in sess.db.visible_teams()
        assert internal_id not in win.teams_tab._team_items
        assert win.transfers_tab.left.cmb.findData(internal_id) < 0
    list_texts = [win.teams_tab.lst.item(i).text().strip() for i in range(win.teams_tab.lst.count())]
    assert any(txt.startswith("Classics / Legends") for txt in list_texts), "Missing Classics / Legends group"
    for tid_shown, item in win.teams_tab._team_items.items():
        label_part = item.text().strip().rsplit("(", 1)[0].strip()
        assert label_part and label_part != "-", f"Unnamed team shown: {tid_shown} -> {item.text()!r}"

    # Verify PES 2021 profile shows Match rules > Substitutions per team and Replace a league in Create
    prof21 = cfg.get_profile("pes2021")
    if prof21.is_configured():
        sess21 = EditorSession(prof21)
        win21 = MainWindow(cfg, sess21)
        create21 = [a.text() for a in win21.menuBar().actions()[1].menu().actions() if not a.isSeparator()]
        assert create21 == ["Create new club...", "Replace a league (PES 2021)..."], create21
        tools21 = [a.text().replace("&&", "&") for a in win21.menuBar().actions()[2].menu().actions() if a.menu()]
        assert "Match rules" in tools21, tools21
        for internal_id in (140, 2469, 2696, 4971, 5129):
            assert internal_id not in win21.teams_tab._team_items
        win21.close()
    tid = 101 if 101 in sess.db.teams else next(iter(sess.db.teams))
    sq = SquadDialog(sess, tid, win)
    sq.close()

    kd = GameKitsDialog(sess, tid, win)
    kd.close()

    pid = sess.db.team_squads[tid][0].player_id
    pd = PlayerDialog(sess, pid, win)
    pd.close()

    seld = SelectionDialog(sess, 9, win)
    seld.close()

    ntd = NewTeamDialog(sess, win)
    ntd.close()

    nld = NewLeagueDialog(sess, win)
    nld.close()

    sd = SettingsDialog(cfg, prof, win)
    sd.close()

    win.teams_tab.league_panel.show_competition(9)
    win.tabs.setCurrentWidget(win.transfers_tab)
    win.tabs.setCurrentWidget(win.cups_tab)
    win.close()
    print("[OK] PySide6 offscreen GUI instantiation (MainWindow 3 tabs, LeaguePanel, Transfers, Cups, Kits, Squad, Player, Selection, NewTeam, Settings)")


def test_team_license_flag() -> None:
    """Fake clubs (Team.bin +0x54 = 0x04, e.g. Ceres Negros 200) get licensed (0x0F) when edited."""
    from pes21editor.core.pesdb import T_REC, TeamRecord

    raw = bytearray(T_REC)
    raw[0x08:0x0C] = (200).to_bytes(4, "little")
    raw[0x54] = 0x04
    t = TeamRecord.from_bytes(bytes(raw))
    assert not t.licensed
    t.licensed = True
    b = t.to_bytes()
    assert b[0x54] == 0x0F and TeamRecord.from_bytes(b).licensed
    raw[0x54] = 0x0C  # Classics clubs: real crest, still licensed for kits.lua
    assert TeamRecord.from_bytes(bytes(raw)).licensed

    # Internal ML teams (140/2469/2696 ML Default with +0x4F=0x53, and 4971/5129 empty Testimonial/World Selection shells)
    ml_def = bytearray(T_REC)
    ml_def[0x08:0x0C] = (2469).to_bytes(4, "little")
    ml_def[0x4F] = 0x53
    assert TeamRecord.from_bytes(bytes(ml_def)).is_internal_ml
    tob = bytearray(T_REC)
    tob[0x08:0x0C] = (4971).to_bytes(4, "little")
    tob[0x52] = 0xA0
    tob[0x53] = 0x48
    tob[0x54] = 0x00
    assert TeamRecord.from_bytes(bytes(tob)).is_internal_ml
    cl = bytearray(T_REC)
    cl[0x08:0x0C] = (900).to_bytes(4, "little")
    cl[0x170:0x170 + 19] = b"Rainmakers Classics"
    cl[0x54] = 0x0D
    t_cl = TeamRecord.from_bytes(bytes(cl))
    assert t_cl.is_classic and not t_cl.is_internal_ml
    print("[OK] Team license (+0x54), internal ML filter & Classics detection")


def test_edit_file_players_and_roles() -> None:
    """EDIT00000000: old misplaced player entries are dropped, and roles follow their player."""
    import struct

    from pes21editor.core import editfile as ef

    raw = bytearray(ef.GP_START + 2 * ef.GP_SIZE)
    bin_rec = bytearray(ef.P_REC)  # a Player.bin record, as older versions wrote it
    struct.pack_into("<I", bin_rec, 8, 5001)
    bin_rec[0x44:0x44 + 9] = b"Misplaced"
    youth = bytearray(bin_rec)
    struct.pack_into("<I", youth, 0, 777)  # +0x00 holds a youth club id, not a player
    real = bytearray(ef.P_REC)  # the game's own entry: id at +0x00, name at +0x36
    struct.pack_into("<I", real, 0, 5002)
    struct.pack_into("<I", real, 8, 5001)  # ability bits that happen to look like an id
    real[0x36:0x36 + 24] = b"Edited Inside The Game 1"
    made = bytearray(real)
    struct.pack_into("<I", made, 0, 0x80000001)  # created inside the game
    entries = [bin_rec, real, youth, made]
    for i, r in enumerate(entries):
        raw[ef.P_START + i * ef.P_REC:ef.P_START + (i + 1) * ef.P_REC] = r
    struct.pack_into("<H", raw, 0x60, len(entries))
    struct.pack_into("<H", raw, 0x64, 1)
    struct.pack_into("<I", raw, ef.T_START, 101)
    ids = list(range(5000, 5020))
    struct.pack_into("<I", raw, ef.R_START, 101)
    struct.pack_into("<40I", raw, ef.R_START + 4, *(ids + [0] * 20))
    lineup = list(range(19, -1, -1)) + list(range(20, 40))  # XI = ids[19], ids[18], ...
    struct.pack_into("<I", raw, ef.GP_START, 101)
    raw[ef.GP_START + ef.GP_LINEUP_OFF:ef.GP_START + ef.GP_LINEUP_OFF + 40] = bytes(lineup)
    raw[ef.GP_START + ef.GP_ROLE_OFF:ef.GP_START + ef.GP_ROLE_OFF + 8] = bytes([18, 10, 0xFF, 17, 3, 19, 0xFF, 0xFF])

    with tempfile.TemporaryDirectory() as tmp:
        # A save file around that payload, encrypted with a throwaway key
        key = bytes(range(64))
        hdr = struct.pack("<4I", len(raw), 0, 0, 0)
        plain = bytes(64) + hdr + bytes(ef.FILE_HEADER - 64 - len(hdr))
        file_raw = bytearray(bytes(range(256)) + bytes(64) + bytes(ef.FILE_HEADER) + raw)
        rk, _ = ef._headers(bytes(file_raw), key)
        file_raw[ef.HEADER:ef.HEADER + ef.FILE_HEADER] = ef.crypt_stream(ef._xor_long(rk, ef.FILE_HEADER), plain)
        file_raw[ef.HEADER + ef.FILE_HEADER:] = ef.crypt_stream(ef._xor_long(rk, 2), bytes(raw))
        path = os.path.join(tmp, "EDIT00000000")
        with open(path, "wb") as fh:
            fh.write(file_raw)
        e = ef.EditFile(path, key)
        known = set(ids)
        assert e.misplaced_player_slots(known) == [0, 2]
        assert e.remove_misplaced_players(known) == 2 and e.remove_misplaced_players(known) == 0
        assert e.edited_player_count == 2 and set(e.player_slots) == {5002, 0x80000001}

        # Same order as the editors save it (XI first); 5017 (third of the XI) leaves and 6000 comes in
        squad = [(pid, 1) for pid, _ in e.ordered_squad(101)]
        squad[2] = (6000, 1)
        assert e.put_squad(101, squad)
        e.save()
        # A starter leaves and the rest move up: the others keep their slot, the best fit comes in
        e2 = ef.EditFile(path, key)
        before = [pid for pid, _ in e2.ordered_squad(101)]
        left = [(pid, 1) for pid in before if pid != before[4]] + [(7000, 1)]
        assert e2.put_squad(101, left, lambda pid, role: 90 if pid == 5001 else 50)
        after = [pid for pid, _ in e2.ordered_squad(101)]
        assert after[:11] == before[:4] + [5001] + before[5:11] and after[-1] == 7000, after
        chosen = [(pid, 1) for pid in reversed(before[1:])]
        assert e2.put_squad(101, chosen, lambda pid, role: 50)
        assert [pid for pid, _ in e2.ordered_squad(101)] == [pid for pid, _ in chosen]  # a new order is respected
        e2.data[ef.GP_START + ef.GP_ROLE_OFF] = 39
        assert e2.repair_roles() == 1 and e2.data[ef.GP_START + ef.GP_ROLE_OFF] == 10 and e2.repair_roles() == 0
        e = ef.EditFile(path, key)
    assert e.edited_player_count == 2
    assert bytes(e.data[ef.P_START:ef.P_START + 2 * ef.P_REC]) == bytes(real + made)
    at = ef.GP_START + ef.GP_ROLE_OFF
    roles = list(e.data[at:at + 8])
    new = [pid for pid, _ in e.squads[101]]
    assert [new[r] if r != 0xFF else None for r in roles[:6]] == [5018, 5010, None, 6000, 5003, 5019], roles
    assert roles[6:] == [0xFF, 0xFF]
    print("[OK] EDIT00000000: misplaced players dropped, captain & takers follow their player")


def test_nothing_gets_damaged():
    """The faults of 2027-01-02 (doc 24): stale Player.bin, old squads, repeated ids, damaged saves."""
    import struct
    import types

    from pes21editor.core import backup, cpk, gamesync
    from pes21editor.core import editfile as ef
    from pes21editor.core import pesdb

    def rec(pid, tag):
        r = bytearray(pesdb.P_REC)
        struct.pack_into("<I", r, 8, pid)
        r[0x44:0x44 + len(tag)] = tag
        return bytes(r)

    # A game update (v2) under a Player.bin made from v1, with one edited and one created player
    v1 = {p: rec(p, b"v1") for p in range(1, 11)}
    v2 = {**v1, 2: rec(2, b"v2"), 3: rec(3, b"v2"), 11: rec(11, b"v2")}
    live = {**v1, 3: rec(3, b"mine"), 200001: rec(200001, b"made")}
    players, added, updated = gamesync.merge_players(live, [v2, v1])
    assert (added, updated) == (1, 1) and players[3] == live[3] and players[2] == v2[2]
    assert set(players) == set(range(1, 12)) | {200001}
    assert gamesync.merge_players(players, [v2, v1]) is None  # nothing left to do
    assert gamesync.merge_players({p: rec(p, b"other game") for p in range(1, 11)}, [v2, v1]) is None

    # The archive written for programs that only read .cpk files
    files = {"common/etc/pesdb/Player.bin": b"p" * 3000, "common/etc/pesdb/Team.bin": b"t"}
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "data_extra.cpk")
        backup.write_atomic(path, cpk.build(files))
        arc = cpk.Cpk(path)
        assert {n: arc.read(n) for n in arc.files} == files and os.listdir(tmp) == ["data_extra.cpk"]

        # New ids: their own range, inside the engine's limit
        db = pesdb.PesDatabase.__new__(pesdb.PesDatabase)
        db.players = pesdb.LazyPlayerDict()
        db.players.load_raw(rec(186534, b"last"))
        assert db.next_player_id() == 200001
        db.players.load_raw(rec(200001, b"a") + rec(pesdb.MAX_PLAYER_ID, b"b"))
        assert db.next_player_id() == 200002

        # Our older Player.bin must be rewritten when another folder's newer one was loaded
        folder = os.path.join(tmp, "livecpk", "OURS", "common", "etc", "pesdb")
        os.makedirs(folder)
        open(os.path.join(folder, "Player.bin"), "wb").close()
        for name in ("competitions", "comp_entries", "_reg_records", "teams", "assignments", "tactics_rows", "formations"):
            setattr(db, name, [])
        db.pesdb_dir = None
        db.source = types.SimpleNamespace(where=lambda inner: "livecpk/OTHER")
        out = os.path.join(tmp, "livecpk", "OURS")
        assert db.stale_tables(out) == {"Player"}
        db.source = types.SimpleNamespace(where=lambda inner: "livecpk/OURS")
        assert db.stale_tables(out) == set()

        # Changes made by another program after loading are noticed
        edit = os.path.join(tmp, "EDIT00000000")
        backup.write_atomic(edit, b"1")
        watch = gamesync.FileWatch(edit, "", out)
        watch.check()
        backup.write_atomic(edit, b"22")
        try:
            watch.check()
            raise AssertionError("change not noticed")
        except gamesync.ChangedOutside:
            pass

    # Two league clubs and their players
    data = bytearray(ef.GP_START + 2 * ef.GP_SIZE)
    struct.pack_into("<H", data, 0x64, 2)
    squads = {101: list(range(1000, 1018)), 102: list(range(2000, 2018))}
    for i, (tid, ids) in enumerate(squads.items()):
        struct.pack_into("<I", data, ef.T_START + i * ef.T_SIZE, tid)
        struct.pack_into("<41I", data, ef.R_START + i * ef.R_SIZE, tid, *(ids + [0] * 22))
        struct.pack_into("<40H", data, ef.R_START + i * ef.R_SIZE + 164, *(list(range(1, 19)) + [0] * 22))
        struct.pack_into("<I", data, ef.L_START + i * 4, tid)
        gp = ef.GP_START + i * ef.GP_SIZE
        struct.pack_into("<I", data, gp, tid)
        for preset in ef.GP_PRESET_OFFS:
            for voff in (0, 0x21, 0x42):
                data[gp + preset + voff:gp + preset + voff + 11] = bytes(range(11))
        data[gp + ef.GP_LINEUP_OFF:gp + ef.GP_LINEUP_OFF + 40] = bytes(range(40))
    for i in range(2):  # the same in-game player stored twice
        struct.pack_into("<I", data, ef.P_START + i * ef.P_REC, 1000)
    struct.pack_into("<H", data, 0x60, 2)

    def load(raw):
        e = ef.EditFile.__new__(ef.EditFile)
        e.path, e.data = "", bytearray(raw)
        e._index()
        return e

    known = set(squads[101]) | set(squads[102]) | {3000}
    e = load(data)
    assert set(e.problems(known)) == {("player", 1000)}
    struct.pack_into("<2H", e.data, ef.R_START + 164, 7, 7)
    assert set(e.problems(known)) == {("player", 1000), ("shirts", 101)}
    assert e.repair(known) == 2 and e.problems(known) == {}

    def session(**squad_ids):
        place = [pesdb.AssignmentRecord(0, pid, tid, 0) for tid, ids in squads.items() for pid in ids]
        sdb = types.SimpleNamespace(
            players={p: None for p in known}, teams=dict.fromkeys(squads), assignments=place,
            rebuild_indexes=lambda: None,
            team_squads={int(k[1:]): [pesdb.AssignmentRecord(0, p, 0, 0) for p in v] for k, v in squad_ids.items()},
        )
        return types.SimpleNamespace(db=sdb, edit_file=load(data), modified_teams=set(), modified_tactics=set(),
                                     modified_squads={int(k[1:]) for k in squad_ids}, team_formation=None)

    real_score = gamesync.lineup.score
    gamesync.lineup.score = lambda player, role: 0
    try:
        # Signing a player takes him out of his old club; repeated shirt numbers are spread
        s = session(t101=squads[101] + [2017])
        staged = gamesync.staged_edit(s)
        assert staged.problems(known) == {} and 2017 not in [p for p, _ in staged.squads[102]]
        assert len(s.edit_file.squads[102]) == 18  # the loaded file is not touched until it is saved
        # A squad that is too small, or a player nobody knows, is never written
        for bad in (squads[101][:12], squads[101] + [999999]):
            try:
                gamesync.staged_edit(session(t101=bad))
                raise AssertionError("a damaged save was accepted")
            except ValueError as exc:
                assert "Nothing was saved" in str(exc)
    finally:
        gamesync.lineup.score = real_score

    # Squads shown are the save file's, in its line-up order, and stay so when something else changes
    s = session()
    moved = s.edit_file
    struct.pack_into("<I", moved.data, ef.R_START + 4 + 17 * 4, 3000)  # 1017 left, 3000 arrived
    moved.data[ef.GP_START + ef.GP_LINEUP_OFF:ef.GP_START + ef.GP_LINEUP_OFF + 18] = bytes(range(17, -1, -1))
    moved._index()
    assert gamesync.use_edit_squads(s.db, moved) == 1
    rows = sorted((a for a in s.db.assignments if a.team_id == 101), key=lambda a: a.place)
    assert [a.player_id for a in rows] == [3000] + list(range(1016, 999, -1))
    print("[OK] Game updates, EDIT00000000 squads and damaged saves are handled")


def test_clubs_missing_from_the_save():
    """New clubs (2027-01-02): called "Irlanda" and with Ireland's line-up positions as their XI."""
    import struct
    import types

    from pes21editor.core import editfile as ef
    from pes21editor.core import gamesync, pesdb

    def team(tid, name, national=False):
        r = bytearray(1532)
        struct.pack_into("<I", r, 8, tid)
        r[0x170:0x170 + len(name)] = name
        if national:
            r[0x47] = 0x80
            r[0x1B6:0x1BD] = b"Irlanda"
        return pesdb.TeamRecord.from_bytes(bytes(r))

    clone = team(1, b"Ireland", True)
    clone.name = "Cobreloa"
    clone.drop_source_identity(team(100, b"Audax"))
    raw = clone.to_bytes()
    assert b"Irlanda" not in raw and not raw[0x47] & 0x80 and raw[0x170:0x178] == b"Cobreloa"

    data = bytearray(ef.GP_START + ef.GP_SIZE)
    ids = list(range(1000, 1020))
    struct.pack_into("<H", data, 0x64, 1)
    struct.pack_into("<I", data, ef.T_START, 1)
    struct.pack_into("<41I", data, ef.R_START, 1, *(ids + [0] * 20))
    struct.pack_into("<I", data, ef.GP_START, 1)
    lineup = [0, 4, 3, 12, 9, 13, 14, 18, 17, 16, 15, 1, 2, 5, 6, 7, 8, 10, 11] + list(range(19, 40))
    data[ef.GP_START + ef.GP_LINEUP_OFF:ef.GP_START + ef.GP_LINEUP_OFF + 40] = bytes(lineup)
    data[ef.GP_START + ef.GP_ROLE_OFF:ef.GP_START + ef.GP_ROLE_OFF + 6] = bytes([12] * 6)
    e = ef.EditFile.__new__(ef.EditFile)
    e.path, e.data = "", data
    e._index()
    own = e.ordered_squad(1)
    squads = {1: [pesdb.AssignmentRecord(0, p, 1, 0) for p, _ in own], 71581: [pesdb.AssignmentRecord(0, 5, 71581, 0)]}
    s = types.SimpleNamespace(db=types.SimpleNamespace(teams={1: None, 71581: None}, team_squads=squads), edit_file=e,
                              modified_squads=set())
    s.mark_squad_modified = s.modified_squads.add
    assert gamesync.line_up_missing_clubs(s) == 1 and s.modified_squads == {1}
    e.put_squad(1, [(a.player_id, a.shirt_num) for a in squads[1]])
    assert [p for p, _ in e.ordered_squad(1)] == [p for p, _ in own]
    assert e.gp_lineup_order[1] == list(range(40)) == [a.order for a in squads[1]] + list(range(20, 40))
    assert e.squads[1][e.data[ef.GP_START + ef.GP_ROLE_OFF]][0] == 1012  # still the same captain
    s.modified_squads.clear()
    assert gamesync.line_up_missing_clubs(s) == 1 and not s.modified_squads  # nothing left to do
    print("[OK] Clubs missing from EDIT00000000: own name and own starting XI")


def test_best_eleven_by_position() -> None:
    """"Best XI" (2027-01-02): players out of position, and nothing for clubs in EDIT00000000."""
    import types

    from pes21editor.core import gamesync, lineup, rating
    from pes21editor.core.pesdb import AssignmentRecord, FormationSlot, PesDatabase

    def player(pos, level, also=(), foot=0):
        return types.SimpleNamespace(
            abil=[level] * 25, reg_pos=pos, weak_acc=1, foot=foot,
            pos_rating=[2 if r == pos else dict(also).get(r, 0) for r in range(13)],
            overall=lambda: rating.overall([level] * 25, [2] * 13, pos, 1))

    roles = (0, 1, 1, 3, 2, 4, 4, 7, 6, 12, 12)  # 4-2-2-2
    slots = [FormationSlot(i, r, 10, 30 + 40 * (i % 2)) for i, r in enumerate(roles)]
    squad = [player(0, 85), player(0, 80), player(12, 90), player(12, 88), player(12, 86), player(12, 85)]
    squad += [player(5, 88), player(5, 87)]  # better, but they never play on the wings
    squad += [player(r, 70) for r in (1, 1, 3, 2, 4, 4)] + [player(7, 70), player(8, 72, {6: 2}.items())]
    got = lineup.best_eleven(squad, slots)
    assert [squad[j].reg_pos for j in got] == [0, 1, 1, 3, 2, 4, 4, 7, 8, 12, 12] and got[0] == 0
    assert {got[9], got[10]} == {2, 3}
    # A place is not wasted: the only player who can also play at left back goes there, not to the centre
    two = [player(1, 80, {2: 2}.items()), player(1, 79)]
    assert lineup.best_eleven(two, [FormationSlot(0, 1, 10, 50), FormationSlot(1, 2, 10, 15)]) == [1, 0]
    left = [player(1, 80), player(1, 80, foot=1)]
    assert lineup.best_eleven(left, [FormationSlot(0, 1, 10, 63), FormationSlot(1, 1, 10, 41)]) == [0, 1]

    # A club in EDIT00000000 uses the formation stored there and is saved there; a hidden starter stays
    db = types.SimpleNamespace(
        players=dict(enumerate(squad, 1)), teams={7: types.SimpleNamespace()}, dirty_tables=set(),
        team_squads={7: [AssignmentRecord(i, i + 1, 7, i << 10) for i in range(len(squad))]})
    for name in ("best_eleven_for_formation",):
        setattr(db, name, types.MethodType(getattr(PesDatabase, name), db))
    db._line_of = PesDatabase._line_of
    hidden = [(1, 1), (2, 2), (3, 3), (999999, 4)] + [(i, i) for i in range(4, 17)]
    s = types.SimpleNamespace(db=db, team_formation=lambda tid, v: slots, marked=[], edit_file=types.SimpleNamespace(
        gp_slots={7: 0}, ordered_squad=lambda tid: hidden))
    s.mark_squad_modified = s.marked.append
    assert gamesync.best_elevens(s) == 1 and s.marked == [7]
    rows = db.team_squads[7]
    assert [a.order for a in rows] == list(range(len(squad)))
    assert [squad[a.player_id - 1].reg_pos for a in rows[:10]] == [0, 1, 1, 2, 4, 4, 7, 8, 12, 12]  # no right back
    assert gamesync.best_elevens(s) == 0
    print("[OK] Best XI: the best player for each position of the club's formation")


def test_overall_like_the_game() -> None:
    """Overall formula of PES 2021 (FL 2027 shows Courtois at 87) and the search of the ability shift."""
    from pes21editor.core import rating

    grades = [2] * 13
    flat = [rating.overall([v] * 25, grades, 12, 0) for v in (40, 60, 70, 80, 99)]
    assert flat == [40, 53, 72, 86, 109], flat
    assert rating.overall([40] * 20 + [85] * 5, grades, 0, 0) == 70
    for pos in range(13):
        for target in (55, 68, 77, 88):
            s = rating.shift_for(lambda n: rating.overall([min(99, max(40, 70 + n))] * 25, grades, pos, 1), target)
            got = rating.overall([min(99, max(40, 70 + s))] * 25, grades, pos, 1)
            assert abs(got - target) <= 1, (pos, target, got)
    assert rating.shift_for(lambda n: 70 + n // 3, 70) == 0  # already there: nothing moves
    print("[OK] Overall formula of the game and ability shift")


def _tiny_db(folder: str):
    """A database with one league and one cup, and 60 clubs without a league (no game files needed)."""
    from pes21editor.core import pesdb as P

    comp = bytearray(P.COMP_REC)
    comp[0], comp[3] = 67, 18 << 3
    regs = b""
    for cid, rid, kind in ((67, 67, 4), (68, 68, 3), (68, 12322, 3)):
        r = bytearray(P.REG_REC)
        r[2:4], r[8], r[9] = rid.to_bytes(2, "little"), cid, kind
        regs += bytes(r)
    teams = b""
    for tid in range(1, 61):
        t = bytearray(P.T_REC)
        t[8:12] = tid.to_bytes(4, "little")
        teams += bytes(t)
    for name, raw in (("Player", b""), ("Team", teams), ("PlayerAssignment", b""), ("Competition", bytes(comp)),
                      ("CompetitionRegulation", regs), ("CompetitionEntry", b"")):
        with open(os.path.join(folder, name + ".bin"), "wb") as fh:
            fh.write(P.wesys_pack(raw))
    return PesDatabase(folder)


def test_new_competitions_and_world_file() -> None:
    """Regulation ids a season can use, and fl26world.txt in step with the leagues of the editor."""
    from pes21editor.core import pesdb as P, worldconf as W

    assert not set(P.EXTRA_LEAGUE_REG_IDS) & set(P.CUP_REG_IDS)
    with tempfile.TemporaryDirectory() as tmp:
        db = _tiny_db(tmp)
        b = db.create_new_league("Primera B", "CHL_B", conf=4, team_ids=list(range(1, 17)), area=18)
        c = db.create_new_league("Segunda", "CHL_C", conf=4, team_ids=list(range(17, 31)), area=18)
        cup = db.create_domestic_cup("Copa B", "CHL_CUP_B", b.id, team_ids=list(range(1, 17)))
        rb, rc = W.league_reg_id(db, b.id), W.league_reg_id(db, c.id)
        assert (rb, rc) == (11, 60), (rb, rc)  # was 12323 once the native ids were gone
        rcup = next(int.from_bytes(r[2:4], "little") for r in db._reg_records if r[8] == cup.id)
        assert rcup in P.CUP_REG_IDS, rcup
        for i in range(20):  # past the 15 native ids
            last = db.create_new_league(f"L{i}", f"L{i}", conf=4, area=18)
        assert W.league_reg_id(db, last.id) in P.EXTRA_LEAGUE_REG_IDS
        low = [int.from_bytes(r[2:4], "little") & 0x3FF for r in db._reg_records]
        assert len(set(low)) == len(low) - (12322 & 0x3FF in low[:2]), low

        db = _tiny_db(tmp)
        b = db.create_new_league("Primera B", "CHL_B", conf=4, team_ids=list(range(1, 17)), area=18)
        sider = os.path.join(tmp, "sider")
        os.makedirs(os.path.join(sider, "modules"))
        path, bdir = W.world_path(sider), os.path.join(tmp, "bak")
        assert W.apply(db, sider, bdir) is None and not os.path.exists(path)  # never created by a save
        db.link_promotion_relegation(67, b.id)
        W.create(db, sider, bdir)

        def lines() -> list[str]:
            with open(path, encoding="utf-8", newline="") as fh:
                return fh.read().splitlines()

        first = lines()
        assert first[:2] == ["# fl26world 1", "world PES21EditorAIo"]
        assert " conf=0 " in first[2] and " tier=2 above=67 promote=3 demote=0 clubs=16 " in first[2], first
        assert first[2].endswith(" name=Primera B") and len(first) == 3, first
        assert W.apply(db, sider, bdir) is None  # nothing to change, nothing written

        keep = "league 500 cid=9 conf=2 name=Somebody else's conf=7"
        with open(path, "a", encoding="utf-8", newline="") as fh:
            fh.write(keep + "\n")
        c = db.create_new_league("Segunda", "CHL_C", conf=4, team_ids=list(range(17, 31)), area=18)
        db.link_promotion_relegation(b.id, c.id)
        assert W.apply(db, sider, bdir) == path
        now = lines()
        assert " demote=3 " in now[2] and keep in now, now
        assert now[4].startswith("league 60 ") and " tier=3 above=11 promote=3 demote=0 clubs=14 " in now[4], now
        assert W.set_cup(sider, 68, 11, 32, bdir) and lines()[2].endswith(" cup=68 cupall=1 cupn=32 name=Primera B")
        d = db.create_new_league("Otra", "CHL_D", conf=4, team_ids=list(range(31, 41)), area=18)
        db.link_promotion_relegation(d.id, b.id)  # linked elsewhere: the old upper division lets go
        assert db.get_promotion_relegation(67) == (None, None), db.get_promotion_relegation(67)
        assert db.get_promotion_relegation(b.id) == (d.id, c.id)
        db.link_promotion_relegation(67, b.id)
        db.delete_competition(d.id)
        db.delete_competition(c.id)
        W.apply(db, sider, bdir)
        assert len(lines()) == 4 and " demote=0 " in lines()[2], lines()

        # conf goes before the name, which takes the rest of the line
        text, changed = W.patch_text("league 93 cid=1 conf=4 name=B\r\nleague 94 cid=2 name=C\r\n", {93, 94})
        assert text == "league 93 cid=1 conf=0 name=B\r\nleague 94 cid=2 conf=0 name=C\r\n", text
        assert changed == [93, 94]
    print("[OK] New league / cup ids and fl26world.txt")


def test_sider_modules_installer() -> None:
    """FL Mod Studio's modules: fresh, update of ours, other versions untouched, one of each twin, load order."""
    import json

    from pes21editor.core import chaincups, packmodules as M

    res_dir = M._resources_dir()
    for folder in ("sider_fl27", "sider_pack"):
        for n in os.listdir(os.path.join(res_dir, folder)):
            head = M._read(os.path.join(res_dir, folder, n))[:2]
            assert (head == b"MZ") == n.endswith(".dll"), n

    def read(p: str) -> bytes:
        return M._read(p)

    with tempfile.TemporaryDirectory() as tmp:
        sider, bak = os.path.join(tmp, "s"), os.path.join(tmp, "b")
        mods, ini = os.path.join(sider, "modules"), os.path.join(sider, "sider.ini")
        os.makedirs(mods)
        stock = '[sider]\r\nluajit.ext.enabled = 1\r\nlua.enabled = 1\r\n\tlua.module = "common\\kits.lua"\r\n'
        with open(ini, "w", newline="") as fh:
            fh.write(stock)
        a = M.install_fl27_leagues_engine(sider, bak)
        assert len(a.copied) == 4 and len(a.registered) == 4, a
        b = M.install_fl27_pack_modules(sider, bak)
        assert not b.kept and not b.updated, b
        text = read(ini).decode()
        assert text.count("\r\n") == text.count("\n")
        got = [M._module_of(ln) for ln in text.split("\r\n")]
        on = [n for n, act in got if act and n in M.ORDER or n in M.TWIN]
        order = [M.ORDER.index(M._canon(n)) for n in on]
        assert order == sorted(set(order)), on  # in order and no twin twice
        assert on[0] == "fl26gameguard" and "fl26wm" in on
        assert all(ln in text.split("\r\n") for ln in stock.split("\r\n"))
        assert text.index("fl26wm") < text.index("common\\kits.lua")
        before = read(ini)
        again = M.install_fl27_pack_modules(sider, bak)
        assert read(ini) == before and not (again.copied or again.updated or again.registered), again

        # an older chain of ours with the cup block: updated, block kept
        with open(os.path.join(res_dir, "previous_modules.json"), encoding="utf-8") as fh:
            previous = json.load(fh)
        chaincups.set_cup(sider, 68, 67, 93, 32, backup_root=bak)
        chain = os.path.join(mods, "fl26chain.lua")
        assert M.install_fl27_pack_modules(sider, bak).kept == []  # the block alone is not another version
        cups = chaincups.read_cups(sider)
        with open(chain, "ab") as fh:
            fh.write(b"-- old\n")
        previous["fl26chain.lua"] = [M._digest(chaincups.without_block(read(chain)))]
        real, M.json.load = M.json.load, lambda fh: previous
        try:
            up = M.install_fl27_pack_modules(sider, bak)
        finally:
            M.json.load = real
        assert up.updated == ["fl26chain.lua"] and chaincups.read_cups(sider) == cups, up
        assert not read(chain).endswith(b"-- old\n")

        # somebody else's version: the whole module stays, its .dll too
        with open(os.path.join(mods, "fl26swiss.lua"), "wb") as fh:
            fh.write(b"-- mine\n")
        os.remove(os.path.join(mods, "fl26swiss.dll"))
        other = M.install_fl27_pack_modules(sider, bak)
        assert other.kept == ["fl26swiss.lua"] and not os.path.exists(os.path.join(mods, "fl26swiss.dll")), other

        # both twins on and a module at the end: one is switched off, the order is repaired
        r = M.Installed()
        src = ['lua.module = "fl26caps.lua"', 'lua.module = "fl26regs600.lua"', 'lua.module = "fl26regs2000.lua"',
               ';lua.module = "fl26wm.lua"', 'lua.module = "x.lua"', 'lua.module = "fl26gameguard.lua"']
        out = M.arrange(src, ["fl26gameguard", "fl26caps", "fl26regs600", "fl26wm"], r)
        assert out == ['lua.module = "fl26gameguard.lua"', 'lua.module = "fl26caps.lua"',
                       ';lua.module = "fl26regs2000.lua"', 'lua.module = "fl26regs600.lua"',
                       'lua.module = "x.lua"', 'lua.module = "fl26wm.lua"'], out
        assert r.disabled == ["fl26regs2000.lua"] and r.registered == ["fl26wm.lua"] and r.reordered, r
        open(os.path.join(sider, "PES2021.exe"), "w").close()
        for fn in (M.install_fl27_leagues_engine, M.install_fl27_pack_modules):
            try:
                fn(sider, bak)
            except ValueError:
                continue
            raise AssertionError("FL26 modules went into PES 2021")
    print("[OK] FL Mod Studio modules installer")


def test_import_keeps_other_clubs_players() -> None:
    """A team file brings its own players: ids with somebody else's face, or used by other teams, stay out."""
    import base64
    import tempfile
    import types

    from pes21editor.core import pesdb as P, team_io

    with tempfile.TemporaryDirectory() as tmp:
        db = _tiny_db(tmp)
    cpks = []
    nothing = lambda _x: None  # noqa: E731
    ses = types.SimpleNamespace(
        db=db, profile=types.SimpleNamespace(output_livecpk_dir=lambda: ""), game_files=types.SimpleNamespace(cpks=cpks),
        mark_team_modified=nothing, mark_player_modified=db.mark_player_dirty, mark_squad_modified=nothing)

    def record(name, height=180):
        rec = P.PlayerRecord.from_bytes(bytes(P.P_REC))
        rec.names, rec.height = [name] * len(rec.names), height
        return rec.to_bytes()

    def load(tid, n, tag, start=0):
        rows = [{"shirt_num": i + 1, "raw_b64": base64.b64encode(record(f"{tag} {i}")).decode()}
                for i in range(start, n)]
        rep = team_io.apply_team_payload(ses, tid, {"name": tag, "players": rows})
        return rep["players_updated"], rep["players_created"], rep["players_restored"]

    def squad(tid):
        return [db.players[a.player_id].name for a in db.team_squads.get(tid, [])]

    def ids(tid):
        return [a.player_id for a in db.team_squads[tid]]

    # empty club, and never more than the game's limit
    assert load(5, 45, "New") == (0, 40, 0)
    assert squad(5) == [f"New {i}" for i in range(40)] and [a.shirt_num for a in db.team_squads[5]][:3] == [1, 2, 3]
    # again: same people, same ids
    before = ids(5)
    assert load(5, 40, "New") == (40, 0, 0) and ids(5) == before

    # a club that shares its players with another one
    stars = [db.create_player_from_raw(record(f"Star {i}", 190)).id for i in range(20)]
    for tid in (6, 7):
        for pid in stars:
            db.add_player_to_team(pid, tid)
    assert load(7, 18, "Kid") == (0, 18, 0)
    assert squad(7) == [f"Kid {i}" for i in range(18)] and ids(6) == stars and squad(6)[0] == "Star 0"
    assert not set(ids(7)) & set(stars)

    # damage of an older version: the shared players were overwritten. Importing again repairs them
    raw = b"".join(db.players[p].to_bytes() for p in stars)
    cpks.append(types.SimpleNamespace(files={"common/etc/pesdb/Player.bin": 0}, read=lambda _n: P.wesys_pack(raw)))
    for n, pid in enumerate(stars):
        bad = P.PlayerRecord.from_bytes(record(f"Old {n}"))
        bad.id = pid
        bad.to_bytes()
        db.players[pid] = bad
        db.add_player_to_team(pid, 8)
    assert squad(6)[0] == "Old 0"
    assert load(8, 20, "Old") == (0, 20, 20)
    assert squad(6) == [f"Star {i}" for i in range(20)] and ids(6) == stars
    assert squad(8) == [f"Old {i}" for i in range(20)] and not set(ids(8)) & set(stars)
    # a short file leaves the club with the game's minimum
    assert load(8, 3, "Few") == (0, 3, 0) and len(squad(8)) == 16
    print("[OK] import a team without touching other clubs' players")


if __name__ == "__main__":
    test_ftex_roundtrip()
    test_team_license_flag()
    test_uniparam_kit_registration()
    test_edit_file_players_and_roles()
    test_nothing_gets_damaged()
    test_clubs_missing_from_the_save()
    test_best_eleven_by_position()
    test_overall_like_the_game()
    test_new_competitions_and_world_file()
    test_sider_modules_installer()
    test_import_keeps_other_clubs_players()
    if "--ci" in sys.argv:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PySide6.QtWidgets import QApplication
        from pes21editor.ui.selector import GameSelectorDialog
        import pes21editor.ui.cups_tab  # noqa: F401
        import pes21editor.ui.kits_dialog  # noqa: F401
        import pes21editor.ui.league_panel  # noqa: F401
        import pes21editor.ui.main_window  # noqa: F401
        import pes21editor.ui.new_league_dialog  # noqa: F401
        import pes21editor.ui.new_team_dialog  # noqa: F401
        import pes21editor.ui.player_dialog  # noqa: F401
        import pes21editor.ui.selection_dialog  # noqa: F401
        import pes21editor.ui.settings_dialog  # noqa: F401
        import pes21editor.ui.squad_dialog  # noqa: F401
        import pes21editor.ui.transfers_tab  # noqa: F401

        app = QApplication.instance() or QApplication([])
        sel = GameSelectorDialog(AppConfig.load())
        sel.close()
        print("[OK] CI smoke test (imports + offscreen GameSelectorDialog)")
    else:
        test_fl27_core_roundtrip()
        test_gui_offscreen()
    print("\nALL TESTS PASSED!")
