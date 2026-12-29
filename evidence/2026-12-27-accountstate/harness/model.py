#!/usr/bin/env python3
"""Synthetic model of ledger-entry types and directory nodes.

Standard library only. This does not execute postfiatd; type codes, field
requirements, page capacity, and directory link rules are transcribed from
the pinned sources cited in REPORT.md and exercised on synthetic keys.
"""
import hashlib, json, sys
def H(*parts):
    h=hashlib.sha256()
    for p in parts: h.update(str(p).encode()); h.update(b'\0')
    return h.hexdigest()
def K(ns,*parts): return H('keylet',ns,*parts)  # synthetic locator, not sha512Half
# tag, value, name -- ledger_entries.macro (31 rows incl. LEDGER_ENTRY_DUPLICATE)
TYPES=[
 ('ltNFTOKEN_OFFER',0x0037,'NFTokenOffer'),('ltCHECK',0x0043,'Check'),
 ('ltDID',0x0049,'DID'),('ltNEGATIVE_UNL',0x004e,'NegativeUNL'),
 ('ltNFTOKEN_PAGE',0x0050,'NFTokenPage'),('ltSIGNER_LIST',0x0053,'SignerList'),
 ('ltTICKET',0x0054,'Ticket'),('ltACCOUNT_ROOT',0x0061,'AccountRoot'),
 ('ltDIR_NODE',0x0064,'DirectoryNode'),('ltAMENDMENTS',0x0066,'Amendments'),
 ('ltLEDGER_HASHES',0x0068,'LedgerHashes'),('ltBRIDGE',0x0069,'Bridge'),
 ('ltOFFER',0x006f,'Offer'),('ltDEPOSIT_PREAUTH',0x0070,'DepositPreauth'),
 ('ltXCHAIN_OWNED_CLAIM_ID',0x0071,'XChainOwnedClaimID'),
 ('ltRIPPLE_STATE',0x0072,'RippleState'),('ltFEE_SETTINGS',0x0073,'FeeSettings'),
 ('ltXCHAIN_OWNED_CREATE_ACCOUNT_CLAIM_ID',0x0074,'XChainOwnedCreateAccountClaimID'),
 ('ltESCROW',0x0075,'Escrow'),('ltPAYCHAN',0x0078,'PayChannel'),
 ('ltAMM',0x0079,'AMM'),('ltMPTOKEN_ISSUANCE',0x007e,'MPTokenIssuance'),
 ('ltMPTOKEN',0x007f,'MPToken'),('ltORACLE',0x0080,'Oracle'),
 ('ltCREDENTIAL',0x0081,'Credential'),('ltPERMISSIONED_DOMAIN',0x0082,'PermissionedDomain'),
 ('ltDELEGATE',0x0083,'Delegate'),('ltVAULT',0x0084,'Vault'),
 ('ltVALIDATOR_VOTE_STATS',0x008A,'ValidatorVoteStats'),
 ('ltLOAN_BROKER',0x0088,'LoanBroker'),('ltLOAN',0x0089,'Loan')]
CODE={t:v for t,v,_ in TYPES}
COMMON={'sfLedgerIndex':'OPTIONAL','sfLedgerEntryType':'REQUIRED','sfFlags':'REQUIRED'}
FIELDS={
 'AccountRoot':{'sfAccount':'REQUIRED','sfSequence':'REQUIRED','sfBalance':'REQUIRED','sfOwnerCount':'REQUIRED','sfPreviousTxnID':'REQUIRED','sfPreviousTxnLgrSeq':'REQUIRED','sfRegularKey':'OPTIONAL','sfTicketCount':'OPTIONAL'},
 'DirectoryNode':{'sfOwner':'OPTIONAL','sfTakerPaysCurrency':'OPTIONAL','sfTakerPaysIssuer':'OPTIONAL','sfTakerGetsCurrency':'OPTIONAL','sfTakerGetsIssuer':'OPTIONAL','sfExchangeRate':'OPTIONAL','sfIndexes':'REQUIRED','sfRootIndex':'REQUIRED','sfIndexNext':'OPTIONAL','sfIndexPrevious':'OPTIONAL','sfDomainID':'OPTIONAL'},
 'Offer':{'sfAccount':'REQUIRED','sfSequence':'REQUIRED','sfTakerPays':'REQUIRED','sfTakerGets':'REQUIRED','sfBookDirectory':'REQUIRED','sfBookNode':'REQUIRED','sfOwnerNode':'REQUIRED','sfExpiration':'OPTIONAL','sfAdditionalBooks':'OPTIONAL'},
 'RippleState':{'sfBalance':'REQUIRED','sfLowLimit':'REQUIRED','sfHighLimit':'REQUIRED','sfLowNode':'OPTIONAL','sfHighNode':'OPTIONAL','sfLowQualityIn':'OPTIONAL','sfHighQualityOut':'OPTIONAL'}}
MAX_ENTRIES=32; MAX_PAGES_OLD=262144
class SLE:
    def __init__(self,typ,key,fields=None): self.typ,self.key,self.fields=typ,key,dict(fields or {})
class Keylet:
    def __init__(self,typ,key): self.typ,self.key=typ,key
    def check(self,sle): return sle.typ==self.typ  # ltANY/ltCHILD handled by callers below
def page_key(root,index): return root if index==0 else K('DIR_NODE',root,index)
def quality_key(base,q):
    b=bytearray(bytes.fromhex(base)); b[-8:]=q.to_bytes(8,'big'); return b.hex()
def get_quality(key): return int.from_bytes(bytes.fromhex(key)[-8:],'big')
def quality_next(key): return format((int(key,16)+(1<<64))%(1<<256),'064x')
class Directory:
    """Pages keyed by page number; root is page 0. Links mirror ApplyView:
    root.sfIndexPrevious names the last page, each page sfIndexNext chains
    forward with 0 terminating, sfRootIndex is the root key on every page."""
    def __init__(self,root,describe=None):
        self.root=root; self.describe=describe or {}; self.pages={}
    def _new_page(self,num,key):
        self.pages[num]={'indexes':[key],'root':self.root,'next':0,
                         'prev':(num-1 if num>1 else 0),'describe':dict(self.describe)}
    def add(self,key,preserve=False,typ=None):
        if preserve and typ!='ltOFFER': return None  # dirAppend: offers only
        if 0 not in self.pages: self._new_page(0,key); return 0
        last=self.pages[0]['prev']; node=self.pages[last]; idx=node['indexes']
        if len(idx)<MAX_ENTRIES:
            if key in idx: raise ValueError('double insertion')
            if preserve: idx.append(key)
            else:
                idx.sort(); pos=0
                while pos<len(idx) and idx[pos]<key: pos+=1
                idx.insert(pos,key)
            return last
        page=last+1
        if page==0: return None
        node['next']=page; self.pages[0]['prev']=page
        self._new_page(page,key); return page
    def remove(self,page,key,keep_root=False):
        if page not in self.pages: return False
        node=self.pages[page]
        if key not in node['indexes']: return False
        node['indexes'].remove(key)
        if node['indexes']: return True
        if page==0:
            if keep_root: return True
            if node['next']==0 and node['prev']==0: del self.pages[0]
            return True
        prev,nxt=node['prev'],node['next']
        self.pages[prev]['next']=nxt; self.pages[nxt]['prev']=prev
        del self.pages[page]
        if not keep_root and nxt==0 and prev==0 and not self.pages[0]['indexes']:
            del self.pages[0]
        return True
    def empty_delete(self):
        if 0 not in self.pages: return False
        root=self.pages[0]
        if root['indexes']: return False
        if root['next']==0 and root['prev']==0: del self.pages[0]
        return True
    def delete_all(self):
        seen=[]; page=0
        while page in self.pages:
            seen.extend(self.pages[page]['indexes']); nxt=self.pages[page]['next']
            del self.pages[page]
            if not nxt: break
            page=nxt
        return seen
    def items(self):
        out=[]; page=0
        while page in self.pages:
            out.extend(self.pages[page]['indexes']); nxt=self.pages[page]['next']
            if not nxt: break
            page=nxt
        return out
checks=[]
def ck(name,cond): checks.append((name,bool(cond)))
acct='acct-alice'; acct2='acct-bob'
root_key=K('OWNER_DIR',acct)
ck('type_table_31_rows',len(TYPES)==31)
ck('type_values_unique',len({v for _,v,_ in TYPES})==31)
ck('type_names_unique',len({n for _,_,n in TYPES})==31)
ck('account_root_code_0x0061',CODE['ltACCOUNT_ROOT']==0x0061)
ck('dir_node_code_0x0064',CODE['ltDIR_NODE']==0x0064)
ck('offer_code_0x006f',CODE['ltOFFER']==0x006f)
ck('ripple_state_code_0x0072',CODE['ltRIPPLE_STATE']==0x0072)
ck('codes_fit_uint16',all(0<v<=0xFFFF for _,v,_ in TYPES))
ck('ltANY_zero_not_concrete',0 not in CODE.values())
ck('ltCHILD_sentinel_distinct',0x1CD2 not in CODE.values())
ck('deprecated_codes_not_reused',not ({0x006e,0x0063,0x0067}&set(CODE.values())))
ck('common_ledger_entry_type_required',COMMON['sfLedgerEntryType']=='REQUIRED')
ck('common_flags_required',COMMON['sfFlags']=='REQUIRED')
ck('common_ledger_index_optional',COMMON['sfLedgerIndex']=='OPTIONAL')
ck('account_root_required_core',all(FIELDS['AccountRoot'][f]=='REQUIRED' for f in ('sfAccount','sfSequence','sfBalance','sfOwnerCount')))
ck('dir_node_indexes_root_required',FIELDS['DirectoryNode']['sfIndexes']=='REQUIRED' and FIELDS['DirectoryNode']['sfRootIndex']=='REQUIRED')
ck('dir_node_owner_optional',FIELDS['DirectoryNode']['sfOwner']=='OPTIONAL')
ck('dir_node_book_fields_optional',all(FIELDS['DirectoryNode'][f]=='OPTIONAL' for f in ('sfTakerPaysCurrency','sfTakerGetsIssuer','sfExchangeRate','sfDomainID')))
ck('offer_dual_node_fields_required',FIELDS['Offer']['sfBookNode']=='REQUIRED' and FIELDS['Offer']['sfOwnerNode']=='REQUIRED' and FIELDS['Offer']['sfBookDirectory']=='REQUIRED')
ck('ripple_state_low_high_node_optional',FIELDS['RippleState']['sfLowNode']=='OPTIONAL' and FIELDS['RippleState']['sfHighNode']=='OPTIONAL')
sle=SLE('ltACCOUNT_ROOT',K('ACCOUNT',acct))
ck('sle_key_and_type_carried',sle.key==K('ACCOUNT',acct) and sle.typ=='ltACCOUNT_ROOT')
ck('keylet_check_match',Keylet('ltACCOUNT_ROOT',sle.key).check(sle))
ck('keylet_check_mismatch',not Keylet('ltDIR_NODE',sle.key).check(sle))
ck('account_vs_owner_dir_locators_distinct',K('ACCOUNT',acct)!=K('OWNER_DIR',acct))
ck('owner_dir_differs_by_account',K('OWNER_DIR',acct)!=K('OWNER_DIR',acct2))
ck('page_zero_is_root',page_key(root_key,0)==root_key)
ck('page_nonzero_distinct_and_stable',page_key(root_key,1)!=root_key and page_key(root_key,1)==page_key(root_key,1) and page_key(root_key,1)!=page_key(root_key,2))
book_base=quality_key(K('BOOK_DIR','USD','XRP','iss','iss2'),0)
ck('book_base_quality_zero',get_quality(book_base)==0)
ck('quality_in_last_8_bytes_be',get_quality(quality_key(book_base,0x0102030405060708))==0x0102030405060708 and quality_key(book_base,5)[:48]==book_base[:48])
ck('quality_next_steps_above_quality',int(quality_next(quality_key(book_base,7)),16)-int(quality_key(book_base,7),16)==(1<<64))
ck('dir_capacity_constants',MAX_ENTRIES==32 and MAX_PAGES_OLD==262144)
d=Directory(root_key,{'sfOwner':acct}); keys=[K('child',i) for i in range(5)]
pages=[d.add(k) for k in reversed(keys)]
ck('owner_insert_creates_root_page0',pages==[0]*5 and d.pages[0]['root']==root_key)
ck('owner_insert_sorted_within_page',d.pages[0]['indexes']==sorted(keys))
ck('owner_describe_sets_sfOwner',d.pages[0]['describe']=={'sfOwner':acct})
try: d.add(keys[0]); dup=False
except ValueError: dup=True
ck('double_insertion_rejected',dup)
ck('dir_append_rejects_non_offer',Directory(root_key).add(keys[0],preserve=True,typ='ltCHECK') is None)
b=Directory(book_base,{'sfExchangeRate':123}); offer_keys=[K('offer',i) for i in (9,3,7)]
bp=[b.add(k,preserve=True,typ='ltOFFER') for k in offer_keys]
ck('book_append_preserves_insertion_order',bp==[0,0,0] and b.pages[0]['indexes']==offer_keys)
ck('book_describe_has_no_owner','sfOwner' not in b.pages[0]['describe'] and b.pages[0]['describe']['sfExchangeRate']==123)
big=Directory(root_key,{'sfOwner':acct}); many=[K('bulk',i) for i in range(70)]
mp=[big.add(k) for k in many]
ck('page_fills_at_32_then_spills',mp[31]==0 and mp[32]==1 and mp[64]==2 and len(big.pages[0]['indexes'])==32)
ck('root_prev_names_last_page',big.pages[0]['prev']==2)
ck('forward_chain_links',big.pages[0]['next']==1 and big.pages[1]['next']==2 and big.pages[2]['next']==0)
ck('page1_prev_omitted_default_zero',big.pages[1]['prev']==0 and big.pages[2]['prev']==1)
ck('every_page_root_index_is_root',all(p['root']==root_key for p in big.pages.values()))
ck('items_traverse_all_pages',sorted(big.items())==sorted(many) and len(big.items())==70)
ck('remove_missing_key_false',big.remove(0,K('nope'))==False)
ck('remove_missing_page_false',big.remove(99,many[0])==False)
# empty a middle page: page1 holds 32 keys; removing all unlinks it
mid=list(big.pages[1]['indexes'])
for k in mid: big.remove(1,k)
ck('empty_middle_page_unlinked',1 not in big.pages and big.pages[0]['next']==2 and big.pages[2]['prev']==0)
r=Directory(root_key); r.add(keys[0])
ck('remove_last_keep_root_true',r.remove(0,keys[0],keep_root=True) and 0 in r.pages and r.pages[0]['indexes']==[])
ck('empty_dir_delete_removes_root',r.empty_delete() and r.pages=={})
r2=Directory(root_key); r2.add(keys[1])
ck('remove_last_keep_root_false_erases',r2.remove(0,keys[1],keep_root=False) and r2.pages=={})
r3=Directory(root_key); r3.add(keys[2])
ck('empty_dir_delete_refuses_nonempty',r3.empty_delete()==False and 0 in r3.pages)
# offer dual membership + trustline dual owner dirs
owner=Directory(root_key,{'sfOwner':acct}); book=Directory(book_base,{})
ok=K('OFFER',acct,42); op=owner.add(ok); bpage=book.add(ok,preserve=True,typ='ltOFFER')
ck('offer_in_owner_and_book_dirs',ok in owner.items() and ok in book.items() and op==0 and bpage==0)
ck('offer_delete_removes_both',owner.remove(op,ok) and book.remove(bpage,ok) and owner.pages=={} and book.pages=={})
low,high=sorted([acct,acct2]); line=K('TRUST_LINE',low,high,'USD')
dl=Directory(K('OWNER_DIR',low)); dh=Directory(K('OWNER_DIR',high))
ck('trustline_in_both_owner_dirs',dl.add(line)==0 and dh.add(line)==0 and line in dl.items() and line in dh.items())
ck('line_locator_order_canonical',K('TRUST_LINE',*sorted([acct2,acct]),'USD')==line)
dd=Directory(root_key); seq=[K('del',i) for i in range(40)]
for k in seq: dd.add(k)
seen=dd.delete_all()
ck('dir_delete_callbacks_all_then_empty',sorted(seen)==sorted(seq) and dd.pages=={})
passed=sum(1 for _,ok_ in checks if ok_)
lines=['synthetic=true executes_postfiatd=false model=ledger_entry_and_directory_nodes']
for name,ok_ in checks:
    lines.append(f"{'PASS' if ok_ else 'FAIL'} {name} sha256={H(name,ok_)}")
lines.append(f"SUMMARY passed={passed} total={len(checks)} synthetic=true executes_postfiatd=false")
tip=H(*[n for n,_ in checks],passed,len(checks))
lines.append(f"TIP_SHA256={tip}")
if '--json' in sys.argv:
    print('\n'.join(lines))
    print(json.dumps({'synthetic':True,'executes_postfiatd':False,'passed':passed,'total':len(checks),'tip_sha256':tip,'checks':[{'name':n,'pass':o,'sha256':H(n,o)} for n,o in checks]},indent=2,sort_keys=True))
else:
    print('\n'.join(lines))
sys.exit(0 if passed==len(checks) else 1)
