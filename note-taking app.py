"""
Note-Taking App — Struktur Data Lanjut
=======================================
Tugas: Rancang struktur data untuk aplikasi note-taking yang mendukung:
  1. Multiple tags per note      → Multi-Linked List (chain per tag)
  2. Chronological & Alpha views → Doubly Linked List sorted (2 chain berbeda)
  3. Sync status tracking        → Circular Buffer (10 perubahan terakhir)
"""

from datetime import datetime


# ─────────────────────────────────────────────
#  1. NODE: Satu catatan = satu node fisik
#     yang masuk ke BANYAK chain sekaligus.
# ─────────────────────────────────────────────
class NoteNode:
    def __init__(self, note_id: int, title: str, content: str):
        self.note_id = note_id
        self.title = title
        self.content = content
        self.timestamp = datetime.now()
        self.tags: list[str] = []

        # Chain 1 & 2: Doubly Linked List
        # → diurutkan berdasarkan WAKTU (chron) dan JUDUL (alpha)
        self.prevChron: "NoteNode | None" = None
        self.nextChron: "NoteNode | None" = None
        self.prevAlpha: "NoteNode | None" = None
        self.nextAlpha: "NoteNode | None" = None

        # Chain 3+: Multi-Linked List per tag
        # → key = nama tag, value = node berikutnya dalam tag-chain itu
        self.nextByTag: dict[str, "NoteNode | None"] = {}
        self.prevByTag: dict[str, "NoteNode | None"] = {}

    def __repr__(self):
        return f"Note({self.note_id}, '{self.title}', tags={self.tags})"


# ─────────────────────────────────────────────
#  2. SYNC NODE: Satu perubahan dalam circular buffer
# ─────────────────────────────────────────────
class SyncNode:
    def __init__(self, note_id: int, action: str):
        self.note_id = note_id
        self.action = action          # "create", "edit", "delete", "tag"
        self.timestamp = datetime.now()
        self.synced = False
        self.next: "SyncNode | None" = None

    def __repr__(self):
        status = "✓" if self.synced else "○"
        return f"[{status}] {self.action}(note_id={self.note_id})"


# ─────────────────────────────────────────────
#  3. CIRCULAR BUFFER: Menyimpan N perubahan terakhir
#     Ketika penuh, node paling lama tertimpa otomatis.
# ─────────────────────────────────────────────
class SyncBuffer:
    def __init__(self, capacity: int = 10):
        self.capacity = capacity
        self.listRef: SyncNode | None = None   # selalu menunjuk node TERAKHIR (tail)
        self.size = 0

    def add_change(self, note_id: int, action: str):
        """Tambah perubahan baru ke circular buffer."""
        new_node = SyncNode(note_id, action)

        if self.listRef is None:
            # Buffer kosong: node menunjuk dirinya sendiri
            new_node.next = new_node
            self.listRef = new_node
            self.size = 1
        else:
            # Insert di antara tail dan head
            new_node.next = self.listRef.next   # new_node.next = head lama
            self.listRef.next = new_node        # tail.next = new_node
            self.listRef = new_node             # tail sekarang = new_node
            if self.size < self.capacity:
                self.size += 1
            else:
                # Buffer penuh → geser head (node terlama tertimpa)
                self.listRef.next = self.listRef.next.next

    def get_all_changes(self) -> list[SyncNode]:
        """Ambil semua perubahan (dari yang paling lama ke terbaru)."""
        if self.listRef is None:
            return []
        changes = []
        head = self.listRef.next   # head = satu langkah setelah tail
        cur = head
        for _ in range(self.size):
            changes.append(cur)
            cur = cur.next
        return changes

    def mark_all_synced(self):
        """Tandai semua perubahan sebagai sudah tersinkronisasi."""
        for node in self.get_all_changes():
            node.synced = True

    def __repr__(self):
        return f"SyncBuffer(size={self.size}/{self.capacity}, changes={self.get_all_changes()})"


# ─────────────────────────────────────────────
#  4. NOTE COLLECTION: Pengelola utama
#     Memegang semua chain dan registry tag.
# ─────────────────────────────────────────────
class NoteCollection:
    def __init__(self, sync_capacity: int = 10):
        # Doubly Linked List — urutan waktu
        self.chronHead: NoteNode | None = None
        self.chronTail: NoteNode | None = None

        # Doubly Linked List — urutan alfabet
        self.alphaHead: NoteNode | None = None
        self.alphaTail: NoteNode | None = None

        # Multi-Linked: kepala setiap tag-chain
        self.tagRegistry: dict[str, NoteNode | None] = {}

        # Circular buffer untuk sync tracking
        self.syncBuffer = SyncBuffer(sync_capacity)

        self._id_counter = 1

    # ── INSERT ke chain kronologis (urutan timestamp) ──
    def _insert_chron(self, note: NoteNode):
        if self.chronHead is None:
            self.chronHead = self.chronTail = note
        else:
            # Note baru selalu lebih baru → masuk di belakang (tail)
            note.prevChron = self.chronTail
            self.chronTail.nextChron = note
            self.chronTail = note

    # ── INSERT ke chain alfabetis (sorted by title) ──
    def _insert_alpha(self, note: NoteNode):
        if self.alphaHead is None:
            self.alphaHead = self.alphaTail = note
            return
        # Cari posisi berdasarkan title
        cur = self.alphaHead
        while cur is not None and cur.title.lower() < note.title.lower():
            cur = cur.nextAlpha

        if cur is None:
            # Masuk di akhir
            note.prevAlpha = self.alphaTail
            self.alphaTail.nextAlpha = note
            self.alphaTail = note
        elif cur is self.alphaHead:
            # Masuk di awal
            note.nextAlpha = self.alphaHead
            self.alphaHead.prevAlpha = note
            self.alphaHead = note
        else:
            # Masuk di tengah (sebelum cur)
            prev = cur.prevAlpha
            note.nextAlpha = cur
            note.prevAlpha = prev
            prev.nextAlpha = note
            cur.prevAlpha = note

    # ── INSERT ke tag-chain (multi-linked) ──
    def _insert_tag_chain(self, note: NoteNode, tag: str):
        """Masukkan note ke chain milik tag tertentu (sorted by title)."""
        if tag not in self.tagRegistry or self.tagRegistry[tag] is None:
            # Chain kosong
            note.nextByTag[tag] = None
            note.prevByTag[tag] = None
            self.tagRegistry[tag] = note
            return

        # Cari posisi
        cur = self.tagRegistry[tag]
        prev = None
        while cur is not None and cur.title.lower() < note.title.lower():
            prev = cur
            cur = cur.nextByTag.get(tag)

        if prev is None:
            # Masuk di awal chain
            note.nextByTag[tag] = self.tagRegistry[tag]
            if self.tagRegistry[tag]:
                self.tagRegistry[tag].prevByTag[tag] = note
            self.tagRegistry[tag] = note
        else:
            # Masuk setelah prev
            note.nextByTag[tag] = cur
            note.prevByTag[tag] = prev
            prev.nextByTag[tag] = note
            if cur:
                cur.prevByTag[tag] = note

    # ── HAPUS dari tag-chain ──
    def _remove_from_tag_chain(self, note: NoteNode, tag: str):
        prev = note.prevByTag.get(tag)
        nxt = note.nextByTag.get(tag)
        if prev:
            prev.nextByTag[tag] = nxt
        else:
            self.tagRegistry[tag] = nxt
        if nxt:
            nxt.prevByTag[tag] = prev

    # ─────── API PUBLIK ───────

    def add_note(self, title: str, content: str, tags: list[str] = None) -> NoteNode:
        """Tambah catatan baru ke semua chain yang sesuai."""
        note = NoteNode(self._id_counter, title, content)
        self._id_counter += 1
        tags = tags or []
        note.tags = list(tags)

        self._insert_chron(note)
        self._insert_alpha(note)
        for tag in tags:
            self._insert_tag_chain(note, tag)

        self.syncBuffer.add_change(note.note_id, "create")
        return note

    def add_tag(self, note: NoteNode, tag: str):
        """Tambahkan tag ke catatan yang sudah ada."""
        if tag not in note.tags:
            note.tags.append(tag)
            self._insert_tag_chain(note, tag)
            self.syncBuffer.add_change(note.note_id, "tag")

    def remove_tag(self, note: NoteNode, tag: str):
        """Hapus tag dari catatan."""
        if tag in note.tags:
            note.tags.remove(tag)
            self._remove_from_tag_chain(note, tag)
            self.syncBuffer.add_change(note.note_id, "tag")

    def edit_note(self, note: NoteNode, new_content: str):
        """Edit isi catatan."""
        note.content = new_content
        self.syncBuffer.add_change(note.note_id, "edit")

    # ─────── VIEW / TRAVERSAL ───────

    def view_chronological(self) -> list[NoteNode]:
        """Tampilkan semua catatan urut waktu (terlama → terbaru)."""
        result, cur = [], self.chronHead
        while cur:
            result.append(cur)
            cur = cur.nextChron
        return result

    def view_alphabetical(self) -> list[NoteNode]:
        """Tampilkan semua catatan urut A-Z berdasarkan judul."""
        result, cur = [], self.alphaHead
        while cur:
            result.append(cur)
            cur = cur.nextAlpha
        return result

    def view_by_tag(self, tag: str) -> list[NoteNode]:
        """Tampilkan semua catatan dengan tag tertentu."""
        if tag not in self.tagRegistry:
            return []
        result, cur = [], self.tagRegistry[tag]
        while cur:
            result.append(cur)
            cur = cur.nextByTag.get(tag)
        return result

    def search_by_tag(self, tag: str, target_title: str) -> NoteNode | None:
        """Cari catatan berdasarkan tag + judul (early exit karena sorted)."""
        cur = self.tagRegistry.get(tag)
        while cur:
            if cur.title.lower() == target_title.lower():
                return cur
            if cur.title.lower() > target_title.lower():
                break    # early termination karena chain sudah sorted
            cur = cur.nextByTag.get(tag)
        return None


# ─────────────────────────────────────────────
#  DEMO / TEST
# ─────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 55)
    print("  NOTE-TAKING APP — Demo Struktur Data Lanjut")
    print("=" * 55)

    col = NoteCollection(sync_capacity=5)

    # Tambah beberapa catatan
    n1 = col.add_note("Belajar Python", "List comprehension sangat berguna.", tags=["python", "belajar"])
    n2 = col.add_note("Meeting Harian", "Bahas roadmap Q3.", tags=["kerja"])
    n3 = col.add_note("Algoritma Sorting", "Quicksort O(n log n).", tags=["python", "belajar", "algoritma"])
    n4 = col.add_note("Ide Proyek", "Bikin tool CLI untuk manajemen task.", tags=["kerja", "python"])
    n5 = col.add_note("Catatan Harian", "Hari yang produktif.", tags=["personal"])

    # Edit salah satu catatan
    col.edit_note(n2, "Bahas roadmap Q3 dan Q4.")

    # Tambah tag baru ke catatan yang ada
    col.add_tag(n5, "belajar")

    print("\n📅 Chronological View (terlama → terbaru):")
    for n in col.view_chronological():
        print(f"   {n.note_id}. [{n.timestamp.strftime('%H:%M:%S')}] {n.title}  tags={n.tags}")

    print("\n🔤 Alphabetical View (A-Z):")
    for n in col.view_alphabetical():
        print(f"   {n.title}")

    print("\n🏷️  Tag 'python' → notes:")
    for n in col.view_by_tag("python"):
        print(f"   {n.title}")

    print("\n🏷️  Tag 'belajar' → notes:")
    for n in col.view_by_tag("belajar"):
        print(f"   {n.title}")

    print("\n🔄 Sync Buffer (5 terakhir):")
    for ch in col.syncBuffer.get_all_changes():
        print(f"   {ch}")

    print("\n✅ Mark all synced:")
    col.syncBuffer.mark_all_synced()
    for ch in col.syncBuffer.get_all_changes():
        print(f"   {ch}")

    print("\n🔍 Search 'Algoritma Sorting' di tag 'python':")
    found = col.search_by_tag("python", "Algoritma Sorting")
    print(f"   Ditemukan: {found}")

    print("\n🔍 Search 'Tidak Ada' di tag 'python':")
    found = col.search_by_tag("python", "Tidak Ada")
    print(f"   Ditemukan: {found}")

    print("\n📊 Rangkuman Struktur:")
    print(f"   Total catatan : {col._id_counter - 1}")
    print(f"   Tag terdaftar : {list(col.tagRegistry.keys())}")
    print(f"   Sync buffer   : {col.syncBuffer.size}/{col.syncBuffer.capacity} slots terpakai")
    print()