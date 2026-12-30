import React, { useEffect, useMemo, useState } from 'react';
import { Home, Building2, Users, Wallet, Receipt, BarChart3, Settings, Search, Bell, Plus, Menu, X, ArrowUpRight, ArrowDownRight, MoreHorizontal, Download, KeyRound, LogOut, CreditCard, Check } from 'lucide-react';

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000/api';
const money = (v) => new Intl.NumberFormat('en-NG', { style: 'currency', currency: 'NGN', maximumFractionDigits: 0 }).format(Number(v || 0));
const nav = [
  ['Overview', Home], ['Properties', Building2], ['Tenants', Users],
  ['Payments', Wallet], ['Expenses', Receipt], ['Reports', BarChart3], ['Billing', CreditCard],
];
const demo = {
  total_properties: 24, occupied_properties: 19, vacant_properties: 5, total_tenants: 19,
  rent_collected: 42850, total_expenses: 6840,
  recent_payments: [
    {id:1, tenant_name:'Olivia Rhye', rent_period:'December 2026', amount:'2400', payment_date:'2026-12-20', method:'bank_transfer'},
    {id:2, tenant_name:'Phoenix Baker', rent_period:'December 2026', amount:'1850', payment_date:'2026-12-18', method:'card'},
    {id:3, tenant_name:'Lana Steiner', rent_period:'December 2026', amount:'2100', payment_date:'2026-12-17', method:'bank_transfer'},
    {id:4, tenant_name:'Demi Wilkinson', rent_period:'December 2026', amount:'1650', payment_date:'2026-12-15', method:'cash'},
  ]
};

function App() {
  const [page, setPage] = useState(window.location.pathname.includes('/billing/return') ? 'Billing' : window.location.pathname.includes('/payments/return') ? 'Payments' : 'Overview');
  const [mobileOpen, setMobileOpen] = useState(false);
  const [token, setToken] = useState(localStorage.getItem('rentpilot_token') || '');
  const [data, setData] = useState(demo);
  const [properties, setProperties] = useState([]);
  const [tenants, setTenants] = useState([]);
  const [payments, setPayments] = useState(demo.recent_payments);
  const [expenses, setExpenses] = useState([]);
  const [showModal, setShowModal] = useState(false);
  const [notice, setNotice] = useState('');
  const [loading, setLoading] = useState(false);
  const [billingPlans, setBillingPlans] = useState([]);
  const [subscription, setSubscription] = useState({status:'free'});
  const [checkoutBusy, setCheckoutBusy] = useState('');

  const headers = useMemo(() => ({'Content-Type':'application/json', ...(token ? {'Authorization':`Token ${token}`} : {})}), [token]);

  async function api(path, options={}) {
    const res = await fetch(`${API}${path}`, {...options, headers:{...headers, ...(options.headers||{})}});
    if (!res.ok) {
      const body = await res.json().catch(()=>({}));
      throw new Error(body.detail || 'Request failed. Check the API and your login.');
    }
    if (res.status === 204) return null;
    return res.json();
  }

  async function loadAll() {
    if (!token) return;
    setLoading(true);
    try {
      const [d,p,t,pa,e] = await Promise.all([
        api('/dashboard/'), api('/properties/'), api('/tenants/'), api('/payments/'), api('/expenses/')
      ]);
      setData(d); setProperties(p); setTenants(t); setPayments(pa); setExpenses(e);
      const [bp, bs] = await Promise.all([api('/billing/plans/'), api('/billing/subscription/')]);
      setBillingPlans(bp); setSubscription(bs);
      setNotice('');
    } catch (err) { setNotice(err.message); }
    finally { setLoading(false); }
  }
  useEffect(()=>{ loadAll(); }, [token]);

  function demoMode() {
    setToken('');
    localStorage.removeItem('rentpilot_token');
    setData(demo);
    setPayments(demo.recent_payments);
    setProperties([
      {id:1,name:'The Grand Residence',address:'24 Park Avenue, New York',property_type:'apartment',monthly_rent:2400,status:'occupied'},
      {id:2,name:'Maplewood Apartments',address:'8 Maple Street, Brooklyn',property_type:'apartment',monthly_rent:1850,status:'occupied'},
      {id:3,name:'Sunset Villa',address:'14 Ocean Drive, Miami',property_type:'house',monthly_rent:3200,status:'vacant'}
    ]);
    setTenants([{id:1,full_name:'Olivia Rhye',property_name:'The Grand Residence',email:'olivia@example.com',status:'active'},{id:2,full_name:'Phoenix Baker',property_name:'Maplewood Apartments',email:'phoenix@example.com',status:'active'}]);
    setNotice('Demo preview: sample information only. Sign in with a Django API token to manage real records.');
  }

  async function login(e) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    try {
      const res = await fetch(`${API}/auth/token/`, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({username:form.get('username'),password:form.get('password')})});
      if (!res.ok) throw new Error('Login failed. Check your username and password.');
      const result = await res.json();
      localStorage.setItem('rentpilot_token', result.token); setToken(result.token); setNotice('');
    } catch(err) { setNotice(err.message); }
  }

  function logout() { localStorage.removeItem('rentpilot_token'); setToken(''); demoMode(); }
  async function subscribe(tier) {
    if (isDemo) { setNotice('Sign in to your RentPilot account before subscribing.'); return; }
    setCheckoutBusy(tier);
    try { const result = await api('/billing/checkout/', {method:'POST', body:JSON.stringify({tier})}); window.location.href = result.authorization_url; }
    catch(err) { setNotice(err.message); setCheckoutBusy(''); }
  }

  async function createRecord(path, payload) {
    try { await api(`/${path}/`, {method:'POST', body:JSON.stringify(payload)}); setShowModal(false); await loadAll(); setNotice('Saved successfully.'); }
    catch(err) { setNotice(err.message); }
  }

  const isDemo = !token;
  const countLabel = page === 'Properties' ? properties.length : page === 'Tenants' ? tenants.length : page === 'Payments' ? payments.length : expenses.length;

  if (!token && !sessionStorage.getItem('rentpilot-demo')) {
    return <div className="login-shell"><div className="login-card">
      <div className="brand"><div className="brand-mark">R</div><span>rentpilot</span></div>
      <div className="eyebrow">PROPERTY MANAGEMENT, SIMPLIFIED</div>
      <h1>Welcome back.</h1><p className="muted">Sign in to your RentPilot workspace, or explore the sample dashboard.</p>
      <form onSubmit={login} className="login-form">
        <label>Username<input name="username" placeholder="Your Django username" required /></label>
        <label>Password<input name="password" type="password" placeholder="Your password" required /></label>
        <button className="primary full">Sign in <ArrowUpRight size={16}/></button>
      </form>
      <button className="secondary full" onClick={()=>{sessionStorage.setItem('rentpilot-demo','1');demoMode();}}>Explore demo dashboard</button>
      <div className="login-foot">Secure property management for modern landlords.</div>
      {notice && <div className="notice">{notice}</div>}
    </div></div>;
  }

  return <div className="app-shell">
    <aside className={`sidebar ${mobileOpen?'open':''}`}>
      <div className="brand"><div className="brand-mark">R</div><span>rentpilot</span><button className="close-nav" onClick={()=>setMobileOpen(false)}><X/></button></div>
      <div className="workspace"><div className="workspace-icon">W</div><div><b>Workspace</b><small>Property portfolio</small></div><MoreHorizontal size={18}/></div>
      <div className="nav-label">WORKSPACE</div>
      <nav>{nav.map(([name,Icon])=><button key={name} className={page===name?'nav-item active':'nav-item'} onClick={()=>{setPage(name);setMobileOpen(false)}}><Icon size={18}/><span>{name}</span>{name==='Payments'&&<i className="nav-dot"/>}</button>)}</nav>
      <div className="sidebar-bottom"><div className="nav-label">PREFERENCES</div><button className="nav-item"><Settings size={18}/><span>Settings</span></button><div className="profile"><div className="avatar">JD</div><div><b>Jordan Davis</b><small>Property owner</small></div><button title="Sign out" onClick={logout}><LogOut size={17}/></button></div></div>
    </aside>
    <main className="main">
      <header className="topbar"><button className="mobile-menu" onClick={()=>setMobileOpen(true)}><Menu/></button><div className="crumb">Workspace <span>/</span> <b>{page}</b></div><div className="top-actions"><div className="search"><Search size={16}/><input placeholder="Search anything..." /></div><button className="icon-btn"><Bell size={18}/><i/></button><div className="avatar">JD</div></div></header>
      <div className="content">
        {notice && <div className="notice">{notice}<button onClick={()=>setNotice('')}>×</button></div>}
        <div className="page-heading"><div><div className="eyebrow">TUESDAY, DECEMBER 29, 2026</div><h1>{page==='Overview'?'Good morning, Jordan 👋':page}</h1><p className="muted">{page==='Overview'?'Here’s what’s happening with your properties today.':`Manage your ${page.toLowerCase()} in one place.`}</p></div>{!['Billing','Reports'].includes(page) && <button className="primary" onClick={()=>setShowModal(true)}><Plus size={17}/> {page==='Overview'?'Quick action':`Add ${page==='Properties'?'property':page==='Tenants'?'tenant':page==='Payments'?'payment':'expense'}`}</button>}</div>

        {page==='Overview' && <>
          <div className="stats-grid">
            <Stat title="Total properties" value={data.total_properties} note={`${data.occupied_properties||0} occupied · ${data.vacant_properties||0} vacant`} icon={Building2} trend="+8.2%" />
            <Stat title="Active tenants" value={data.total_tenants} note="Across your portfolio" icon={Users} trend="+4.6%" />
            <Stat title="Rent collected" value={money(data.rent_collected)} note="All recorded payments" icon={Wallet} trend="+12.5%" />
            <Stat title="Total expenses" value={money(data.total_expenses)} note="Recorded property costs" icon={Receipt} trend="-2.4%" down />
          </div>
          <div className="grid-main">
            <section className="panel"><div className="panel-head"><div><h3>Revenue overview</h3><p className="muted">Rental income across your portfolio</p></div><select><option>Last 6 months</option><option>This year</option></select></div><RevenueChart/></section>
            <section className="panel occupancy"><div className="panel-head"><div><h3>Portfolio occupancy</h3><p className="muted">Property status breakdown</p></div><MoreHorizontal size={20}/></div><div className="donut-wrap"><div className="donut"><div><b>{data.total_properties?Math.round((data.occupied_properties/data.total_properties)*100):0}%</b><small>Occupied</small></div></div></div><div className="legend"><span><i className="green-dot"/> Occupied <b>{data.occupied_properties||0}</b></span><span><i className="gray-dot"/> Vacant <b>{data.vacant_properties||0}</b></span></div></section>
          </div>
          <section className="panel table-panel"><div className="panel-head"><div><h3>Recent payments</h3><p className="muted">Latest rent payments recorded</p></div><button className="text-btn" onClick={()=>setPage('Payments')}>View all <ArrowUpRight size={15}/></button></div><PaymentTable payments={payments.slice(0,5)}/></section>
        </>}
        {page==='Properties' && <section className="panel table-panel"><div className="panel-head"><div><h3>Your properties</h3><p className="muted">{properties.length} properties in your portfolio</p></div></div><div className="property-grid">{properties.map(p=><div className="property-card" key={p.id}><div className="property-visual"><Building2 size={30}/><span className={p.status==='occupied'?'pill green':'pill gray'}>{p.status}</span></div><h3>{p.name}</h3><p className="muted">{p.address}</p><div className="property-meta"><span>Monthly rent</span><b>{money(p.monthly_rent)}</b></div></div>)}</div>{!properties.length&&<Empty text="No properties yet. Add your first property to get started."/>}</section>}
        {page==='Tenants' && <section className="panel table-panel"><div className="panel-head"><div><h3>Tenant directory</h3><p className="muted">Your tenant contacts and lease details</p></div></div><TenantTable tenants={tenants}/></section>}
        {page==='Payments' && <PaymentsPanel payments={payments} tenants={tenants} api={api} isDemo={isDemo} setNotice={setNotice} onRefresh={loadAll}/>}
        {page==='Expenses' && <section className="panel table-panel"><div className="panel-head"><div><h3>Property expenses</h3><p className="muted">Track repairs and operating costs</p></div></div><ExpenseTable expenses={expenses}/></section>}
        {page==='Billing' && <section className="panel billing-panel"><div className="panel-head"><div><h3>Your subscription</h3><p className="muted">Pay monthly in Nigerian naira through Paystack.</p></div><span className={`pill ${subscription.status==='active'?'green':'gray'}`}>{subscription.status||'free'}</span></div><p className="muted">Current plan: <b>{subscription.tier||'Free'}</b>{subscription.amount_ngn?` · ₦${Number(subscription.amount_ngn).toLocaleString('en-NG')}/month`:''}</p><div className="billing-grid">{billingPlans.map(plan=><div className="billing-card" key={plan.tier}><span className="eyebrow">{plan.tier.toUpperCase()}</span><h2>₦{Number(plan.amount_ngn).toLocaleString('en-NG')}<small>/ month</small></h2><h3>{plan.name}</h3><p className="muted">Monthly access to RentPilot property management.</p><button className="primary full" disabled={checkoutBusy===plan.tier} onClick={()=>subscribe(plan.tier)}>{checkoutBusy===plan.tier?'Connecting…':subscription.tier===plan.tier&&subscription.status==='active'?'Current plan':'Choose plan'} <ArrowUpRight size={16}/></button></div>)}</div><p className="muted small">Prices are starter placeholders and can be changed in your .env file. Checkout requires your Paystack account and a configured secret key.</p></section>}
        {page==='Reports' && <section className="panel"><h3>Portfolio reports</h3><p className="muted">Your financial overview at a glance.</p><div className="report-cards"><div><span>Total collected</span><b>{money(data.rent_collected)}</b></div><div><span>Total expenses</span><b>{money(data.total_expenses)}</b></div><div><span>Net recorded income</span><b>{money(Number(data.rent_collected||0)-Number(data.total_expenses||0))}</b></div></div><p className="muted small">Figures reflect records entered into RentPilot and are not accounting or tax advice.</p></section>}
      </div>
    </main>
    {showModal && <RecordModal page={page} properties={properties} tenants={tenants} onClose={()=>setShowModal(false)} onSave={createRecord} demo={isDemo}/>}
  </div>;
}

function Stat({title,value,note,icon:Icon,trend,down}) {return <div className="stat-card"><div className="stat-top"><span>{title}</span><div className="stat-icon"><Icon size={18}/></div></div><div className="stat-value">{value}</div><div className="stat-bottom"><span>{note}</span><em className={down?'down':''}>{down?<ArrowDownRight size={14}/>:<ArrowUpRight size={14}/>} {trend}</em></div></div>}
function RevenueChart(){const vals=[42,58,49,72,63,88,70,94,76,84,67,100];return <div className="chart"><div className="chart-y"><span>$50k</span><span>$35k</span><span>$20k</span><span>$5k</span></div><div className="bars">{vals.map((v,i)=><div className="bar-col" key={i}><div className="bar" style={{height:`${v}%`}}/><small>{['Jul','Aug','Sep','Oct','Nov','Dec'][i%6]}</small></div>)}</div></div>}
function PaymentsPanel({payments,tenants,api,isDemo,setNotice,onRefresh}) {
  const [account,setAccount]=useState({loading:true}), [banks,setBanks]=useState([]);
  const [bankCode,setBankCode]=useState(''), [accountNumber,setAccountNumber]=useState(''), [accountName,setAccountName]=useState(''), [businessName,setBusinessName]=useState('');
  const [tenantId,setTenantId]=useState(''), [period,setPeriod]=useState(''), [amount,setAmount]=useState(''), [link,setLink]=useState('');
  const [busy,setBusy]=useState(false);
  useEffect(()=>{ if(!isDemo){ api('/rent-payments/settlement-account/').then(setAccount).catch(e=>setNotice(e.message)); api('/rent-payments/banks/').then(setBanks).catch(e=>setNotice(e.message)); } },[isDemo]);
  async function connect(e){e.preventDefault();setBusy(true);try{const b=banks.find(x=>x.code===bankCode);const r=await api('/rent-payments/connect-bank/',{method:'POST',body:JSON.stringify({bank_code:bankCode,bank_name:b?.name||'',account_number:accountNumber,account_name:accountName,business_name:businessName})});setAccount(r);setNotice('Your settlement bank account is connected.');}catch(err){setNotice(err.message);}finally{setBusy(false);}}
  async function createLink(e){e.preventDefault();setBusy(true);try{const r=await api('/rent-payments/checkout/',{method:'POST',body:JSON.stringify({tenant_id:Number(tenantId),rent_period:period,...(amount?{amount:Number(amount)}:{})})});setLink(r.authorization_url);await onRefresh();setNotice(`Payment link created. Reference: ${r.reference}`);}catch(err){setNotice(err.message);}finally{setBusy(false);}}
  return <>
    <section className="panel table-panel" style={{marginBottom:20}}><div className="panel-head"><div><h3>Tenant rent collection</h3><p className="muted">Collect rent through Paystack with automatic settlement split.</p></div>{account?.commission_percent!=null&&<span className="pill green">{account.commission_percent}% RentPilot fee</span>}</div>
      {isDemo?<p className="muted">Sign in to connect a landlord bank account and create tenant payment links.</p>:<>
        {account?.loading?<p className="muted">Checking your settlement account…</p>:!account?.connected?<form className="modal-form" onSubmit={connect}>
          <p className="muted">Connect your bank account. Paystack verifies the account name before creating your settlement subaccount.</p>
          <label>Business / landlord name<input value={businessName} onChange={e=>setBusinessName(e.target.value)} placeholder="Name shown on settlement account" required/></label>
          <label>Bank<select value={bankCode} onChange={e=>setBankCode(e.target.value)} required><option value="">Select bank</option>{banks.map(b=><option key={b.code} value={b.code}>{b.name}</option>)}</select></label>
          <label>10-digit account number<input inputMode="numeric" maxLength="10" value={accountNumber} onChange={e=>setAccountNumber(e.target.value)} required/></label>
          <label>Account name (as shown by your bank)<input value={accountName} onChange={e=>setAccountName(e.target.value)} required/></label>
          <button className="primary" disabled={busy}>{busy?'Verifying…':'Verify and connect bank account'}</button>
        </form>:<div><p><b>{account.account_name}</b> · ****{account.account_number_last4}</p><p className="muted">Landlord receives {account.landlord_share_percent}%; RentPilot receives {account.commission_percent}%, before applicable Paystack fees.</p></div>}
        {account?.connected&&<form className="modal-form" onSubmit={createLink} style={{marginTop:22}}>
          <h3>Create a tenant payment link</h3>
          <label>Tenant<select value={tenantId} onChange={e=>setTenantId(e.target.value)} required><option value="">Select tenant</option>{tenants.map(t=><option key={t.id} value={t.id}>{t.full_name} {t.email?`(${t.email})`:''}</option>)}</select></label>
          <label>Rent period<input value={period} onChange={e=>setPeriod(e.target.value)} placeholder="January 2027" required/></label>
          <label>Amount in NGN (optional; defaults to property monthly rent)<input type="number" min="1" step="0.01" value={amount} onChange={e=>setAmount(e.target.value)}/></label>
          <button className="primary" disabled={busy}>{busy?'Creating…':'Generate Paystack payment link'}</button>
          {link&&<div className="notice"><a href={link} target="_blank" rel="noreferrer">Open Paystack checkout</a> <button type="button" className="text-btn" onClick={()=>navigator.clipboard?.writeText(link).then(()=>setNotice('Payment link copied.'))}>Copy link</button></div>}
        </form>}
      </>}
    </section>
    <section className="panel table-panel"><div className="panel-head"><div><h3>Payment history</h3><p className="muted">Pending and completed rent payments</p></div><button className="secondary"><Download size={15}/> Export</button></div><PaymentTable payments={payments}/></section>
  </>;
}
function PaymentTable({payments}){return <div className="table-scroll"><table><thead><tr><th>TENANT</th><th>RENT PERIOD</th><th>PAYMENT DATE</th><th>METHOD</th><th>AMOUNT</th><th>STATUS</th></tr></thead><tbody>{payments.map(p=><tr key={p.id}><td><div className="person"><div className="avatar small-avatar">{(p.tenant_name||'T').split(' ').map(x=>x[0]).slice(0,2).join('')}</div><b>{p.tenant_name}</b></div></td><td>{p.rent_period}</td><td>{p.payment_date}</td><td>{(p.method||'').replace('_',' ')}</td><td><b>{money(p.amount)}</b></td><td><span className={`pill ${p.status==='pending'?'gray':p.status==='failed'?'red':'green'}`}>{p.status||'success'}</span></td></tr>)}</tbody></table>{!payments.length&&<Empty text="No payment records yet."/>}</div>}
function TenantTable({tenants}){return <div className="table-scroll"><table><thead><tr><th>TENANT</th><th>PROPERTY</th><th>EMAIL</th><th>STATUS</th></tr></thead><tbody>{tenants.map(t=><tr key={t.id}><td><b>{t.full_name}</b></td><td>{t.property_name||'—'}</td><td>{t.email||'—'}</td><td><span className="pill green">{t.status}</span></td></tr>)}</tbody></table>{!tenants.length&&<Empty text="No tenants yet."/>}</div>}
function ExpenseTable({expenses}){return <div className="table-scroll"><table><thead><tr><th>PROPERTY</th><th>CATEGORY</th><th>DATE</th><th>NOTES</th><th>AMOUNT</th></tr></thead><tbody>{expenses.map(e=><tr key={e.id}><td>{e.property_name}</td><td>{e.category}</td><td>{e.expense_date}</td><td>{e.notes||'—'}</td><td><b>{money(e.amount)}</b></td></tr>)}</tbody></table>{!expenses.length&&<Empty text="No expenses recorded yet."/>}</div>}
function Empty({text}){return <div className="empty"><KeyRound size={22}/><p>{text}</p></div>}
function RecordModal({page,properties,tenants,onClose,onSave,demo}) {
  const [form,setForm]=useState({});
  const set=(k,v)=>setForm(s=>({...s,[k]:v}));
  const title=page==='Properties'?'Add property':page==='Tenants'?'Add tenant':page==='Payments'?'Record payment':'Record expense';
  const field=(label,key,type='text',extra={})=><label>{label}<input type={type} value={form[key]||''} onChange={e=>set(key,e.target.value)} required={extra.required!==false} placeholder={extra.placeholder||''}/></label>;
  const select=(label,key,options)=><label>{label}<select value={form[key]||''} onChange={e=>set(key,e.target.value)} required><option value="">Select {label.toLowerCase()}</option>{options.map(([v,l])=><option value={v} key={v}>{l}</option>)}</select></label>;
  function submit(e){e.preventDefault();if(demo){alert('This is demo mode. Sign in with a Django API token to save records.');return;}
    const map={Properties:'properties',Tenants:'tenants',Payments:'payments',Expenses:'expenses'};
    const payload={...form};
    if(page==='Properties') payload.monthly_rent=Number(payload.monthly_rent);
    if(page==='Payments'||page==='Expenses') payload.amount=Number(payload.amount);
    onSave(map[page],payload);
  }
  return <div className="modal-backdrop" onMouseDown={onClose}><div className="modal" onMouseDown={e=>e.stopPropagation()}><div className="modal-head"><div><span className="eyebrow">RENT PILOT WORKSPACE</span><h2>{title}</h2></div><button className="icon-btn" onClick={onClose}><X/></button></div><form onSubmit={submit} className="modal-form">
    {page==='Properties'&&<>{field('Property name','name')}{field('Address','address')}{select('Property type','property_type',[['apartment','Apartment'],['house','House'],['duplex','Duplex'],['commercial','Commercial'],['office','Office space']])}{field('Monthly rent','monthly_rent','number')}{select('Status','status',[['vacant','Vacant'],['occupied','Occupied']])}</>}
    {page==='Tenants'&&<>{field('Full name','full_name')}{field('Email','email','email',{required:false})}{field('Phone','phone','tel',{required:false})}{select('Property','property',properties.map(p=>[p.id,p.name]))}{field('Lease start','lease_start','date',{required:false})}{field('Lease end','lease_end','date',{required:false})}</>}
    {page==='Payments'&&<>{select('Tenant','tenant',tenants.map(t=>[t.id,t.full_name]))}{field('Amount','amount','number')}{field('Payment date','payment_date','date')}{field('Rent period','rent_period','text',{placeholder:'January 2027'})}{select('Payment method','method',[['bank_transfer','Bank transfer'],['cash','Cash'],['card','Card'],['other','Other']])}{field('Reference','reference','text',{required:false})}</>}
    {page==='Expenses'&&<>{select('Property','property',properties.map(p=>[p.id,p.name]))}{select('Category','category',[['repairs','Repairs'],['maintenance','Maintenance'],['cleaning','Cleaning'],['utilities','Utilities'],['taxes','Taxes'],['other','Other']])}{field('Amount','amount','number')}{field('Expense date','expense_date','date')}{field('Notes','notes','text',{required:false})}</>}
    <div className="modal-actions"><button type="button" className="secondary" onClick={onClose}>Cancel</button><button className="primary">Save record</button></div>
  </form></div></div>
}
export default App;
