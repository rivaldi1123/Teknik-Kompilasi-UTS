# ============================================================
#  Mini Compiler — Lexer + Parser (EBNF) + AST + TAC
#  Mata Kuliah: Teknik Kompilasi
# ============================================================

import re

# ─────────────────────────────────────────
#  1. DEFINISI NODE AST
# ─────────────────────────────────────────

class AST:
    pass

class BinOp(AST):
    """Node operasi biner: left OP right"""
    def __init__(self, left, op, right):
        self.left  = left
        self.op    = op
        self.right = right

class Num(AST):
    """Node bilangan (literal)"""
    def __init__(self, value):
        self.value = value

class Var(AST):
    """Node variabel"""
    def __init__(self, name):
        self.name = name

class ParserError(Exception):
    pass


# ─────────────────────────────────────────
#  2. MINI COMPILER
# ─────────────────────────────────────────

class MiniCompiler:
    def __init__(self, source, env):
        # ── TUGAS 1 ──────────────────────────────────────────────────
        # Tambahkan '\^' ke dalam karakter yang dikenali regex
        # Sebelumnya: [+*/()\-]
        # Sesudahnya : [+*/()\-\^]   ← tambah \^
        # ─────────────────────────────────────────────────────────────
        self._tokens = iter(
            re.findall(r'[a-zA-Z_]\w*|\d+(?:\.\d+)?|[+*/()\-\^]', source)
            + ['?']
        )
        self._current     = None
        self._env         = env
        self._temp_count  = 0
        self.advance()

    # ── Lexer helpers ─────────────────────────────────────────────────

    def advance(self):
        """Maju ke token berikutnya."""
        try:
            self._current = next(self._tokens)
        except StopIteration:
            self._current = None

    def expect(self, expected):
        """Pastikan token saat ini sesuai, lalu maju."""
        if self._current != expected and not (
            expected == "ID" and self._current.isalnum()
        ):
            raise ParserError(f"Expected {expected}, found {self._current}")
        token = self._current
        self.advance()
        return token

    # ── Parser (recursive descent, EBNF) ─────────────────────────────
    #
    #  EBNF:
    #    expr   = term   { ('+' | '-') term }
    #    term   = power  { ('*' | '/') power }   ← TUGAS 3
    #    power  = factor { '^' factor }           ← TUGAS 2
    #    factor = NUMBER | VARIABLE | '(' expr ')'
    # ─────────────────────────────────────────────────────────────────

    def factor(self):
        """
        factor = NUMBER | VARIABLE | '(' expr ')'
        Tingkat terendah (prioritas tertinggi).
        """
        token = self._current

        # Angka (integer atau float)
        if token is not None and token.replace('.', '', 1).isdigit():
            self.advance()
            return Num(float(token) if '.' in token else int(token))

        # Variabel — cek keberadaannya di symbol table (Semantic Analysis)
        elif token and token.isalpha():
            if token not in self._env:
                raise ParserError(
                    f"Semantic Error: Undefined variable '{token}'"
                )
            self.advance()
            return Var(token)

        # Ekspresi dalam kurung
        elif token == '(':
            self.advance()
            node = self.expr()
            self.expect(')')
            return node

        raise ParserError(f"Unexpected token: {token}")

    # ── TUGAS 2 ───────────────────────────────────────────────────────
    def power(self):
        """
        power = factor { '^' factor }

        Operator '^' bersifat right-associative secara matematis,
        tapi untuk kesederhanaan tugas ini kita pakai left-associative
        (sama seperti '*' dan '+').

        Catatan right-associative: ganti while + iterasi dengan rekursi:
            right = self.power()   (bukan self.factor())
        """
        node = self.factor()                     # ambil sisi kiri

        while self._current == '^':              # selama token adalah '^'
            op = self._current                   # simpan operator
            self.advance()                       # konsumsi '^'
            right = self.factor()                # ambil sisi kanan
            node = BinOp(left=node, op=op, right=right)  # buat node baru

        return node
    # ─────────────────────────────────────────────────────────────────

    # ── TUGAS 3 ───────────────────────────────────────────────────────
    def term(self):
        """
        term = power { ('*' | '/') power }

        Perubahan dari kode awal:
          - node = self.factor()  →  node = self.power()
          - right = self.factor() →  right = self.power()

        Dengan begitu, '*' dan '/' menangani operand yang sudah
        memproses '^' terlebih dahulu → '^' memiliki prioritas lebih tinggi.
        """
        node = self.power()                      # ← bukan lagi self.factor()

        while self._current in ('*', '/'):
            op = self._current
            self.advance()
            node = BinOp(left=node, op=op, right=self.power())  # ← self.power()

        return node
    # ─────────────────────────────────────────────────────────────────

    def expr(self):
        """
        expr = term { ('+' | '-') term }
        Prioritas paling rendah.
        """
        node = self.term()

        while self._current in ('+', '-'):
            op = self._current
            self.advance()
            node = BinOp(left=node, op=op, right=self.term())

        return node

    # ── Code Generator: Three-Address Code (TAC) ─────────────────────

    def generate_tac(self, node):
        """
        Traversal post-order pada AST untuk menghasilkan TAC.
        Anak kiri dan kanan diselesaikan sebelum simpul induk.
        """
        if isinstance(node, Num):
            return str(node.value)      # literal langsung dikembalikan
        if isinstance(node, Var):
            return node.name            # nama variabel dikembalikan

        # Rekursi ke anak kiri dan kanan terlebih dahulu
        left_val  = self.generate_tac(node.left)
        right_val = self.generate_tac(node.right)

        # Buat temporary variable baru
        self._temp_count += 1
        temp_name = f"t{self._temp_count}"
        print(f"  {temp_name} = {left_val} {node.op} {right_val}")
        return temp_name


# ─────────────────────────────────────────
#  3. UJI COBA
# ─────────────────────────────────────────

def run_test(source_code, symbol_table):
    print("=" * 50)
    print(f"Input : {source_code}")
    print(f"Env   : {symbol_table}")
    try:
        compiler = MiniCompiler(source_code, symbol_table)
        ast_root = compiler.expr()
        print("\n--- Output Three Address Code (TAC) ---")
        result = compiler.generate_tac(ast_root)
        print(f"  result = {result}")
    except Exception as e:
        print(f"Error : {e}")
    print()


# Test 1 — soal utama
run_test("a ^ 2 + b * c", {'a': 5, 'b': 10, 'c': 2})

# Test 2 — ekspresi lebih kompleks
run_test("a ^ 2 ^ 3",     {'a': 2})

# Test 3 — mix semua operator
run_test("a + b ^ 2 * c", {'a': 1, 'b': 3, 'c': 4})

# Test 4 — variabel tidak terdefinisi (semantic error)
run_test("a + z",         {'a': 5})


# ─────────────────────────────────────────
#  4. PERTANYAAN REFLEKSI
# ─────────────────────────────────────────
"""
Q1. Mengapa power() harus dipanggil di dalam term(), bukan sebaliknya?
─────────────────────────────────────────────────────────────────────
Dalam recursive descent parser, SETIAP fungsi memanggil fungsi dengan
prioritas LEBIH TINGGI untuk mendapatkan operandnya.

Hierarki (rendah → tinggi):
    expr()   (+, -)  memanggil  term()
    term()   (*, /)  memanggil  power()
    power()  (^)     memanggil  factor()

Jika term() memanggil power() sebagai operand, artinya '^' sudah
dievaluasi SEBELUM '*' dan '/'. Itulah cara operator precedence
dikodekan: fungsi dengan prioritas lebih rendah selalu memanggil
fungsi dengan prioritas lebih tinggi.

Jika dibalik (power memanggil term), maka '*' dan '/' justru akan
dievaluasi lebih dulu dari '^', yang bertentangan dengan aturan
matematika.

Q2. Apa yang terjadi jika variabel 'z' tidak ada di symbol_table?
──────────────────────────────────────────────────────────────────
Fase Analisis Semantik (di dalam fungsi factor()) akan mendeteksi
bahwa 'z' tidak ada di _env (symbol table), lalu melempar:
    ParserError: "Semantic Error: Undefined variable 'z'"

Ini adalah contoh semantic error (bukan syntax error), karena secara
sintaks ekspresi "a + z" valid, tetapi maknanya tidak — z tidak
memiliki nilai yang bisa dihitung.

Q3. Mengapa instruksi a ^ 2 harus muncul SEBELUM instruksi '+'?
────────────────────────────────────────────────────────────────
TAC dihasilkan dengan traversal POST-ORDER:
  → selesaikan anak kiri dulu
  → selesaikan anak kiri dulu
  → baru proses simpul induk

Untuk ekspresi  "a ^ 2 + b * c", AST-nya:
        +
       / \\
      ^   *
     / \\ / \\
    a  2 b  c

Traversal post-order menghasilkan urutan:
  t1 = a ^ 2      (selesaikan subpohon kiri '+' dulu)
  t2 = b * c      (selesaikan subpohon kanan '+' dulu)
  t3 = t1 + t2    (baru proses '+')

Ini memastikan setiap temporary variable sudah tersedia sebelum
digunakan — prinsip dasar dari Three-Address Code yang benar.
"""