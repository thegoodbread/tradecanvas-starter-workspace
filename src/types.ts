export interface Bar { time:number; open:number; high:number; low:number; close:number }
export interface Quote { time:number; expiry:string; strike:number; bid:number; ask:number; iv:number; volume:number; delta:number; gamma:number; theta:number; vega:number }
export interface Path { entry:string; management:string; status:string; net:number|null; missed:number; tenfold:boolean; retained:boolean; contract?:Quote; deadline?:number; events:{time:number;label:string;price:number|null}[] }
export interface Setup {time:number; level:number; stop:number; timeout:number; paths:Path[]}
export interface Replay {engine:string; storage:string;candidate:Quote|null;bars:Bar[]; chain:Quote[]; setups:Setup[]; index:number; last:number; source:string; symbol:string; expiry:string; hold:number}
export const clock=(t:number)=>new Date(t*1000).toISOString().slice(11,16)
