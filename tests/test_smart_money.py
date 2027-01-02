from src import smart_money as sm

ALAMAT = "0x" + "ab" * 20


def test_peringatan_hanya_untuk_perubahan_besar():
    assert sm.wallet_change(ALAMAT, 1.0, 0.0, 50_000) is None
    assert "LONG" in sm.wallet_change(ALAMAT, -30.0, 30.0, 50_000)
    assert sm.wallet_change(ALAMAT, 30.0, None, 50_000) is None


def test_tafsiran_open_interest():
    assert sm.read_oi(2, 1, 1, 2) == "kemungkinan short menutup posisi"
    assert sm.read_oi(1, 2, 2, 1) == "posisi short baru mulai masuk"
