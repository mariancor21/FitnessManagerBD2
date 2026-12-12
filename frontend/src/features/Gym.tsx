import { useState, type FormEvent } from "react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Feedback, Table } from "@/components/dashboard/shared";
import { api, useApi, dateLabel, today, type Row } from "@/lib/api";

function fields(form: HTMLFormElement) {
  const values = new URLSearchParams();
  new FormData(form).forEach((value, key) => values.set(key, String(value)));
  return values;
}
function useWrite(refresh: () => void) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  async function save(path: string, values: URLSearchParams, success: string) {
    setBusy(true);
    try {
      await api(path, values);
      setMessage(success);
      refresh();
      return true;
    } catch (reason) {
      setMessage((reason as Error).message);
      return false;
    } finally { setBusy(false); }
  }
  return { busy, message, save };
}

const itemCols = [
  { key: "denumire", label: "Echipament" }, { key: "categorie", label: "Categorie" },
  { key: "greutate_kg", label: "kg / bucată" }, { key: "cantitate", label: "Bucăți" },
  { key: "stare", label: "Stare" }, { key: "locatie", label: "Locație" },
];
export function Inventory({ admin }: { admin: boolean }) {
  const state = useApi<{items: Row[]; history: Row[]; totals: Record<string,number>}>("/inventar");
  const [edit, setEdit] = useState<Row | null>(null);
  const [service, setService] = useState<Row | null>(null);
  const action = useWrite(state.reload);
  if (!state.data) return <Feedback loading={state.loading} error={state.error} retry={state.reload}/>;
  const {items, history, totals} = state.data;
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const id = edit?.id_echipament;
    if (await action.save(id ? "/inventar/"+id : "/inventar", fields(event.currentTarget), "Lot salvat.")) setEdit(null);
  }
  return <div className="space-y-5">
    <Card>Disponibile: {totals.DISPONIBIL} · Defecte: {totals.DEFECT} · În mentenanță: {totals.MENTENANTA}</Card>
    {admin && <Button onClick={() => setEdit({})}>Adaugă lot</Button>}
    {edit && admin && <Card><form key={String(edit.id_echipament || "nou")} className="grid gap-3 sm:grid-cols-2" onSubmit={submit}>
      {itemCols.map(({key,label}) => <label key={key}>{label}
        {key === "categorie" || key === "stare" ? <select className="block w-full rounded border p-2" name={key} defaultValue={String(edit[key] || "")}>
          {(key === "categorie" ? ["APARAT","GANTERA","DISC","BARA","ACCESORIU"] : ["DISPONIBIL","DEFECT","MENTENANTA"]).map(v => <option key={v}>{v}</option>)}</select>
        : <Input name={key} defaultValue={String(edit[key] ?? "")} required={key !== "greutate_kg"} maxLength={100}
          type={["greutate_kg","cantitate"].includes(key) ? "number" : "text"} min={key==="cantitate"?1:0} step={key==="greutate_kg"?0.01:1}/>}</label>)}
      <Button disabled={action.busy}>Salvează lotul</Button><Button type="button" variant="outline" onClick={()=>setEdit(null)}>Renunță</Button>
    </form></Card>}
    <Table rows={items} columns={itemCols} caption="Inventar pe loturi" actions={admin ? row=><div className="flex flex-wrap gap-2">
      <Button onClick={()=>setEdit(row)}>Editează</Button>
      <Button variant="outline" onClick={()=>setService(row)}>Mentenanță</Button>
      <Button variant="outline" disabled={action.busy} onClick={()=>{if(window.confirm("Ștergi lotul "+row.denumire+"?")) void action.save("/inventar/"+row.id_echipament+"/stergere",new URLSearchParams(),"Lot șters.");}}>Șterge</Button>
    </div> : undefined}/>
    {service && <form className="grid gap-3" onSubmit={async e=>{e.preventDefault(); if(await action.save("/inventar/"+service.id_echipament+"/mentenanta",fields(e.currentTarget),"Intervenție salvată.")) setService(null);}}>
      <label>Intervenție pentru {service.denumire}<Input name="descriere" required maxLength={1000}/></label>
      <label>Data intervenției<Input type="date" name="data_interventie" defaultValue={today()} max={today()} required/></label>
      <Button disabled={action.busy}>Înregistrează intervenția</Button></form>}
    <Table caption="Istoricul mentenanței" rows={history.map(h=>({...h,denumire:items.find(i=>i.id_echipament===h.id_echipament)?.denumire ?? ""}))}
      columns={[{key:"data_interventie",label:"Data"},{key:"denumire",label:"Echipament"},{key:"descriere",label:"Intervenție"}]}/>
    <p role="status">{action.message}</p>
  </div>;
}

export function Profile({ memberId }: { memberId?: string }) {
  const state = useApi<{member:Row; contracts:Row[]; paid_days:number}>(memberId ? "/profil/"+memberId : "/profil");
  const freezes = useApi<{requests:Row[]}>(memberId ? "/inghetari/membru/"+memberId : "/inghetari");
  const action = useWrite(()=>{state.reload(); freezes.reload();});
  if (!state.data) return <Feedback loading={state.loading} error={state.error} retry={state.reload}/>;
  const {member,contracts,paid_days} = state.data;
  const current = contracts.find(r=>r.curent);
  const activeFreeze = freezes.data?.requests.find(f=>String(f.inceput)<=today() && today()<String(f.sfarsit));
  return <div className="space-y-4">
    <Card><h2 className="text-xl font-semibold">Vechime și abonament</h2>
      <p>Membru din {dateLabel(member.data_inscriere)} · {member.ani} ani și {member.luni} luni</p>
      {activeFreeze && <p>Abonament înghețat. Accesul se reia la {dateLabel(activeFreeze.sfarsit)}.</p>}
      <p>{paid_days} zile contractate prin abonamente cu plată efectuată</p>
      <p>{current ? current.denumire+" · "+dateLabel(current.data_start)+" – "+dateLabel(current.data_sfarsit)+" · "+current.zile_ramase+" zile până la expirare" : "Fără abonament activ în prezent"}</p></Card>
    {current && !memberId && <Card><form className="grid gap-3 sm:grid-cols-3" onSubmit={e=>{e.preventDefault();void action.save("/inghetari/"+current.id_abonament+"/solicita",fields(e.currentTarget),"Înghețarea este activată. Expirarea a fost prelungită.");}}>
      <label>Prima zi de înghețare<Input type="date" name="inceput" defaultValue={today()} min={today()} required/></label>
      <label>Număr de zile<Input type="number" name="zile" defaultValue="1" min="1" max="5" required/></label>
      <Button disabled={action.busy}>Îngheață abonamentul</Button>
    </form></Card>}
    <p role="status">{action.message}</p>
    <Table caption="Istoric abonamente" rows={contracts} columns={[{key:"denumire",label:"Abonament"},{key:"data_start",label:"Activare"},{key:"data_sfarsit",label:"Expirare"},{key:"zile_contractate",label:"Durată contractuală (zile)"},{key:"status",label:"Stare"}]}/>
    {freezes.data ? <Table caption="Istoric înghețări" rows={freezes.data.requests}
      columns={[{key:"id_abonament",label:"Abonament"},{key:"inceput",label:"Prima zi înghețată"},{key:"sfarsit",label:"Acces reluat la"},{key:"autor",label:"Activată de"}]}/> :
      <Feedback loading={freezes.loading} error={freezes.error} retry={freezes.reload}/>}
  </div>;
}
