import sys, sqlite3, shutil
from pathlib import Path
from datetime import date
from PySide6.QtCore import Qt
from PySide6.QtWidgets import *
ROOT=Path(__file__).resolve().parent
for x in ('data','backups','logs'): (ROOT/x).mkdir(exist_ok=True)
DB=ROOT/'data'/'lonchi.db'
def db():
 c=sqlite3.connect(DB,timeout=8); c.row_factory=sqlite3.Row; c.execute('PRAGMA journal_mode=WAL'); return c
def init():
 with db() as c:
  c.executescript("""
  CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY,name TEXT,category TEXT,price REAL,active INTEGER DEFAULT 1);
  CREATE TABLE IF NOT EXISTS sales(id INTEGER PRIMARY KEY,total REAL,payment TEXT,paid REAL,change_due REAL,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
  CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY,sale_id INTEGER,product TEXT,qty INTEGER,price REAL);
  CREATE TABLE IF NOT EXISTS cash(id INTEGER PRIMARY KEY,opening REAL,opened_at TEXT DEFAULT CURRENT_TIMESTAMP,closed_at TEXT,closing REAL);
  CREATE TABLE IF NOT EXISTS expenses(id INTEGER PRIMARY KEY,description TEXT,amount REAL,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
  CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY,name TEXT UNIQUE,balance REAL DEFAULT 0);
  CREATE TABLE IF NOT EXISTS dining_tables(id INTEGER PRIMARY KEY,name TEXT UNIQUE,status TEXT DEFAULT 'Libre');
  """)
  if not c.execute('select count(*) from products').fetchone()[0]:
   c.executemany('insert into products(name,category,price) values(?,?,?)',[('Comida corrida','Comida',85),('Tacos','Antojitos',18),('Quesadilla','Antojitos',35),('Agua fresca','Bebidas',22),('Refresco','Bebidas',25),('Flan','Postres',30)])
  if not c.execute('select count(*) from dining_tables').fetchone()[0]: c.executemany('insert into dining_tables(name) values(?)',[(f'Mesa {i}',) for i in range(1,9)])
STYLE="QMainWindow,QWidget{background:#FFF8EF;color:#3B2A20;font-family:Segoe UI;font-size:15px} QFrame#side{background:#3B2A20;border-radius:16px} QPushButton{background:white;border:1px solid #EAD9CA;border-radius:12px;padding:12px;min-height:38px;font-weight:600} QPushButton:hover{border:2px solid #E8590C} QPushButton#green{background:#2F9E44;color:white;font-size:20px;min-height:54px} QPushButton#orange{background:#E8590C;color:white} QPushButton#nav{background:transparent;color:white;text-align:left;border:0} QLineEdit,QComboBox{background:white;border:1px solid #EAD9CA;border-radius:9px;padding:10px} QTableWidget{background:white;border:1px solid #EAD9CA;border-radius:10px}"
class LONCHI(QMainWindow):
 def __init__(self):
  super().__init__(); self.setWindowTitle('LONCHI — Tu lonchería, más fácil'); self.setMinimumSize(1000,680); self.setStyleSheet(STYLE); self.cart=[]
  base=QWidget(); self.setCentralWidget(base); row=QHBoxLayout(base); side=QFrame(); side.setObjectName('side'); side.setFixedWidth(220); nav=QVBoxLayout(side); logo=QLabel('🥘 LONCHI\nTu lonchería, más fácil'); logo.setStyleSheet('color:white;font-size:22px;font-weight:800;padding:14px'); nav.addWidget(logo); self.pages=QStackedWidget(); self.widgets={}
  for title,key,fn in [('🧾 Venta rápida','sale',self.sale),('🍽 Mesas','tables',self.tables),('🥘 Platillos','menu',self.menu),('💵 Caja','cash',self.cash),('🛍 Gastos','expenses',self.expenses),('🤝 Fiado','credit',self.credit),('📊 Lo que vendí hoy','report',self.report)]:
   b=QPushButton(title); b.setObjectName('nav'); b.clicked.connect(lambda checked=False,k=key:self.go(k)); nav.addWidget(b); p=fn(); self.widgets[key]=p; self.pages.addWidget(p)
  nav.addStretch(); h=QPushButton('❔ ¿Cómo se hace?'); h.setObjectName('nav'); h.clicked.connect(lambda:QMessageBox.information(self,'Ayuda','Elige una sección y sigue los botones grandes. Tus datos se guardan en esta computadora.')); nav.addWidget(h); row.addWidget(side); row.addWidget(self.pages,1); self.go('sale')
 def page(self,title,desc=''):
  w=QWidget(); l=QVBoxLayout(w); t=QLabel(title); t.setStyleSheet('font-size:28px;font-weight:800'); l.addWidget(t); l.addWidget(QLabel(desc)); return w,l
 def go(self,k):
  self.pages.setCurrentWidget(self.widgets[k]); fn=getattr(self,{'sale':'load_products','menu':'load_menu','tables':'load_tables','expenses':'load_expenses','credit':'load_credit','report':'load_report','cash':'load_cash'}[k]); fn()
 def sale(self):
  w,l=self.page('¡Vamos a vender!','Toca un platillo para agregarlo a la cuenta.'); bar=QHBoxLayout(); self.search=QLineEdit(); self.search.setPlaceholderText('Buscar platillo'); self.search.textChanged.connect(self.load_products); self.category=QComboBox(); self.category.addItems(['Todos','Comida','Antojitos','Bebidas','Postres','Extras']); self.category.currentTextChanged.connect(self.load_products); bar.addWidget(self.search); bar.addWidget(self.category); l.addLayout(bar); body=QHBoxLayout(); self.grid=QGridLayout(); wrap=QWidget(); wrap.setLayout(self.grid); body.addWidget(wrap,3); panel=QFrame(); panel.setStyleSheet('background:white;border-radius:14px'); pv=QVBoxLayout(panel); pv.addWidget(QLabel('TU CUENTA')); self.cartview=QTableWidget(0,3); self.cartview.setHorizontalHeaderLabels(['Platillo','Cant.','Importe']); self.cartview.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch); pv.addWidget(self.cartview); self.total=QLabel('$0.00'); self.total.setStyleSheet('font-size:30px;font-weight:900'); self.total.setAlignment(Qt.AlignRight); pv.addWidget(self.total); clear=QPushButton('Vaciar cuenta'); clear.clicked.connect(self.clear_cart); pv.addWidget(clear); pay=QPushButton('COBRAR ✓'); pay.setObjectName('green'); pay.clicked.connect(self.checkout); pv.addWidget(pay); body.addWidget(panel,2); l.addLayout(body,1); return w
 def load_products(self):
  if not hasattr(self,'grid'): return
  while self.grid.count(): self.grid.takeAt(0).widget().deleteLater()
  with db() as c: rows=c.execute("select * from products where active=1 and name like ? and (?='Todos' or category=?)",(('%'+self.search.text()+'%'),self.category.currentText(),self.category.currentText())).fetchall()
  for i,p in enumerate(rows):
   b=QPushButton(p['name']+'\n$'+format(p['price'],'.2f')); b.setMinimumHeight(90); b.clicked.connect(lambda checked=False,x=dict(p):self.add_item(x)); self.grid.addWidget(b,i//3,i%3)
 def add_item(self,p):
  for x in self.cart:
   if x['id']==p['id']: x['qty']+=1; break
  else:self.cart.append({'id':p['id'],'name':p['name'],'price':p['price'],'qty':1})
  self.draw_cart()
 def draw_cart(self):
  self.cartview.setRowCount(len(self.cart)); total=0
  for i,x in enumerate(self.cart):
   amount=x['qty']*x['price']; total+=amount
   for j,v in enumerate((x['name'],str(x['qty']),'$'+format(amount,'.2f'))): self.cartview.setItem(i,j,QTableWidgetItem(v))
  self.total.setText('$'+format(total,',.2f'))
 def clear_cart(self): self.cart=[]; self.draw_cart()
 def checkout(self):
  if not self.cart: QMessageBox.information(self,'Cuenta','Agrega un platillo primero.'); return
  total=round(sum(x['qty']*x['price'] for x in self.cart),2); method,ok=QInputDialog.getItem(self,'Cobrar','Forma de pago',['Efectivo','Tarjeta','Transferencia','Pago mixto'],0,False)
  if not ok:return
  paid=total
  if method=='Efectivo': paid,ok=QInputDialog.getDouble(self,'Cobrar','Total $'+format(total,'.2f')+'. ¿Cuánto recibiste?',total,0,999999,2)
  if not ok:return
  if paid<total: QMessageBox.warning(self,'Falta dinero','La cantidad recibida no cubre la cuenta.'); return
  with db() as c:
   cur=c.execute('insert into sales(total,payment,paid,change_due) values(?,?,?,?)',(total,method,paid,round(paid-total,2))); sid=cur.lastrowid
   c.executemany('insert into items(sale_id,product,qty,price) values(?,?,?,?)',[(sid,x['name'],x['qty'],x['price']) for x in self.cart])
  QMessageBox.information(self,'¡Venta lista!','Cuenta #'+str(sid)+'\nTotal $'+format(total,'.2f')+'\nCambio $'+format(paid-total,'.2f')); self.clear_cart()
 def tables(self):
  w,l=self.page('Mesas y cuentas','Cambia el estado de cada mesa.'); self.tgrid=QGridLayout(); l.addLayout(self.tgrid); return w
 def load_tables(self):
  while self.tgrid.count(): self.tgrid.takeAt(0).widget().deleteLater()
  with db() as c: rows=c.execute('select * from dining_tables').fetchall()
  for i,t in enumerate(rows):
   b=QPushButton(t['name']+'\n'+t['status']); b.setMinimumHeight(90); b.clicked.connect(lambda checked=False,x=dict(t):self.change_table(x)); self.tgrid.addWidget(b,i//4,i%4)
 def change_table(self,t):
  v,ok=QInputDialog.getItem(self,'Mesa',t['name'],['Libre','Ocupada','Por cobrar'],0,False)
  if ok:
   with db() as c:c.execute('update dining_tables set status=? where id=?',(v,t['id']))
   self.load_tables()
 def menu(self):
  w,l=self.page('Nuestros platillos','Agrega y revisa lo que vendes.'); b=QPushButton('＋ Agregar platillo'); b.setObjectName('orange'); b.clicked.connect(self.add_product); l.addWidget(b); self.mt=QTableWidget(0,3); self.mt.setHorizontalHeaderLabels(['Platillo','Categoría','Precio']); l.addWidget(self.mt); return w
 def load_menu(self):
  with db() as c: rows=c.execute('select * from products order by category,name').fetchall()
  self.mt.setRowCount(len(rows))
  for i,p in enumerate(rows):
   for j,v in enumerate((p['name'],p['category'],'$'+format(p['price'],'.2f'))):self.mt.setItem(i,j,QTableWidgetItem(str(v)))
 def add_product(self):
  d=QDialog(self); d.setWindowTitle('Nuevo platillo'); f=QFormLayout(d); name=QLineEdit(); cat=QComboBox(); cat.addItems(['Comida','Antojitos','Bebidas','Postres','Extras']); price=QDoubleSpinBox(); price.setMaximum(999999); price.setPrefix('$'); f.addRow('Nombre',name); f.addRow('Categoría',cat); f.addRow('Precio',price); buttons=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel); buttons.accepted.connect(d.accept); buttons.rejected.connect(d.reject); f.addRow(buttons)
  if d.exec():
   if not name.text().strip(): QMessageBox.warning(self,'Platillo','Escribe un nombre.'); return
   with db() as c:c.execute('insert into products(name,category,price) values(?,?,?)',(name.text().strip(),cat.currentText(),price.value()))
   self.load_menu(); self.load_products()
 def cash(self):
  w,l=self.page('Caja','Abre tu caja y realiza el corte.'); self.cashlabel=QLabel(); self.cashlabel.setStyleSheet('font-size:22px;font-weight:bold'); l.addWidget(self.cashlabel)
  for text,fn in [('Abrir caja',self.open_cash),('Hacer corte',self.close_cash)]: b=QPushButton(text); b.clicked.connect(fn); l.addWidget(b)
  return w
 def load_cash(self):
  with db() as c:s=c.execute('select * from cash where closed_at is null order by id desc limit 1').fetchone()
  self.cashlabel.setText('Caja abierta desde '+s['opened_at'] if s else 'La caja está cerrada.')
 def open_cash(self):
  with db() as c:
   if c.execute('select count(*) from cash where closed_at is null').fetchone()[0]: QMessageBox.information(self,'Caja','Ya hay una caja abierta.'); return
  v,ok=QInputDialog.getDouble(self,'Abrir caja','Fondo inicial',0,0,999999,2)
  if ok:
   with db() as c:c.execute('insert into cash(opening) values(?)',(v,))
   self.load_cash()
 def close_cash(self):
  with db() as c:s=c.execute('select * from cash where closed_at is null order by id desc limit 1').fetchone()
  if not s: QMessageBox.information(self,'Caja','No hay caja abierta.'); return
  with db() as c:sales=c.execute('select coalesce(sum(total),0) from sales where created_at>=?',(s['opened_at'],)).fetchone()[0]
  expected=s['opening']+sales; actual,ok=QInputDialog.getDouble(self,'Corte','Deberías tener $'+format(expected,'.2f')+'. ¿Cuánto tienes?',expected,0,999999,2)
  if ok:
   with db() as c:c.execute('update cash set closing=?,closed_at=CURRENT_TIMESTAMP where id=?',(actual,s['id']))
   QMessageBox.information(self,'Corte','Diferencia $'+format(actual-expected,'.2f')); self.load_cash()
 def expenses(self):
  w,l=self.page('Gastos del día','Registra compras y gastos.'); b=QPushButton('＋ Registrar gasto'); b.clicked.connect(self.add_expense); l.addWidget(b); self.et=QTableWidget(0,3); self.et.setHorizontalHeaderLabels(['Fecha','Concepto','Importe']); l.addWidget(self.et); return w
 def add_expense(self):
  desc,ok=QInputDialog.getText(self,'Gasto','¿Qué compraste?')
  if not ok or not desc:return
  amount,ok=QInputDialog.getDouble(self,'Gasto','¿Cuánto pagaste?',0,0,999999,2)
  if ok:
   with db() as c:c.execute('insert into expenses(description,amount) values(?,?)',(desc,amount))
   self.load_expenses()
 def load_expenses(self):
  with db() as c:rows=c.execute('select created_at,description,amount from expenses order by id desc').fetchall()
  self.et.setRowCount(len(rows))
  for i,r in enumerate(rows):
   for j,v in enumerate((r['created_at'],r['description'],'$'+format(r['amount'],'.2f'))):self.et.setItem(i,j,QTableWidgetItem(str(v)))
 def credit(self):
  w,l=self.page('Fiado','Control de saldos pendientes.'); b=QPushButton('＋ Registrar fiado'); b.clicked.connect(self.add_credit); l.addWidget(b); self.ct=QTableWidget(0,2); self.ct.setHorizontalHeaderLabels(['Cliente','Debe']); l.addWidget(self.ct); return w
 def add_credit(self):
  name,ok=QInputDialog.getText(self,'Fiado','Nombre del cliente')
  if not ok or not name:return
  amount,ok=QInputDialog.getDouble(self,'Fiado','Cantidad pendiente',0,0,999999,2)
  if ok:
   with db() as c:c.execute('insert into customers(name,balance) values(?,?) on conflict(name) do update set balance=balance+excluded.balance',(name,amount))
   self.load_credit()
 def load_credit(self):
  with db() as c:rows=c.execute('select name,balance from customers order by balance desc').fetchall()
  self.ct.setRowCount(len(rows))
  for i,r in enumerate(rows): self.ct.setItem(i,0,QTableWidgetItem(r['name'])); self.ct.setItem(i,1,QTableWidgetItem('$'+format(r['balance'],'.2f')))
 def report(self):
  w,l=self.page('Lo que vendí hoy','Resumen de ventas y gastos.'); self.rlabel=QLabel(); self.rlabel.setStyleSheet('font-size:24px;font-weight:bold;padding:18px'); l.addWidget(self.rlabel); b=QPushButton('Actualizar'); b.clicked.connect(self.load_report); l.addWidget(b); return w
 def load_report(self):
  with db() as c:
   s=c.execute("select count(*),coalesce(sum(total),0) from sales where date(created_at)=date('now','localtime')").fetchone(); e=c.execute("select coalesce(sum(amount),0) from expenses where date(created_at)=date('now','localtime')").fetchone()[0]
  self.rlabel.setText('Ventas: '+str(s[0])+'\n\nVendiste hoy: $'+format(s[1],',.2f')+'\nGastos: $'+format(e,'.2f')+'\n\nVenta menos gastos: $'+format(s[1]-e,'.2f'))
 def closeEvent(self,event):
  try: shutil.copy2(DB,ROOT/'backups'/('lonchi_'+date.today().isoformat()+'.db'))
  except Exception: pass
  event.accept()
if __name__=='__main__':
 init(); app=QApplication(sys.argv); app.setApplicationName('LONCHI'); win=LONCHI(); win.showMaximized(); sys.exit(app.exec())
