"""Monthly departmental docket. One identifier survives re-routing, reopening and re-submission."""
import re
from copy import deepcopy

CLOSED = {"按期完成","超期完成","执行失败","被同类新文件覆盖","因总书记追加批示转入新阶段","未获通过","已重报","暂缓审议"}
DATE = lambda n: "M%02d" % n


def _unique(rows):
    return list(dict.fromkeys(x for x in rows if x))


def _compact(name):
    return re.sub(r"^(苏共中央|苏联)|主席团$|[ 、]","",name or "").replace("克格勃","国家安全委员会")


def _post_matches(agency,post):
    name = _compact(agency)
    if not name:
        return False
    if name == "书记处":
        return post in {"中央书记","苏共中央书记","苏共中央总书记"}
    if name in {"部长会议","最高苏维埃"}:
        return post in {"苏联部长会议主席","苏联最高苏维埃主席团主席"} and name in post
    return name in post or (len(name)>2 and name.endswith("部") and name[:-1]+"部长" in post)


def _seats(hard):
    rows=[]
    for person in (hard.get("personnel_registry") or {}).get("records") or []:
        if person.get("alive") is False or person.get("retired") or person.get("recommendation_pool_excluded"):
            continue
        for role in person.get("active_roles") or []:
            post=role.get("post") or ""
            if not post or "待核" in post or "待补" in post:
                continue
            rows.append({"name":person["name"],"post":post,"group":role.get("group_id"),"acting":bool(role.get("acting")),
                         "grievance":person.get("cadre_grievance_delta") or 0,"age":person.get("age")})
    return rows


def _holder(agency,seats,vacancies,offices):
    # An unverified principal and a known vacancy have different effects.
    choices=[r for r in seats if r["group"] not in {"politburo_members","politburo_candidates"} and _post_matches(agency,r["post"])]
    principal=next((r for r in choices if not re.search("副局长|副主席|副部长|副主任|第一副",r["post"].split("、")[0])),None)
    gap=max([v["months"] for v in vacancies if _post_matches(agency,v["role"]["post"])]+[0])
    dynamic=offices.get(agency) or {}
    if dynamic.get("vacant_count") and not dynamic.get("filled_count"):
        gap=max(1,gap)
    acting=next((r for r in choices if r["acting"]),None)
    if acting:
        return acting["name"]+"（代理）",0,acting["grievance"]+2
    if principal and not gap:
        return principal["name"],0,principal["grievance"]
    return ("正职待补" if gap else "由机关办公部门经办，负责人待档案核准"),gap,0


def _mobility(model, hard, prior, n, text, seats):
    state=hard.get("non_roster_cadre_natural_flow_state") or {}
    comp=state.get("components") or {}
    channels=[("地方党委、共和国机关","national_cadre_language_balance","grassroots_party_motivation","机关执行率","地方任职、当地语言及共和国党委意见"),
              ("工业部委和企业","specialist_supply_absorption","graduate_assignment_fit","企业执行力","工厂任职经历、所学专业及生产成绩"),
              ("共青团、党校和高等学校","party_school_capacity","grassroots_party_motivation","全党团结","党校学习成绩、基层工作年限和原单位鉴定")]
    vacancies=hard.get("unfilled_posts") or []
    useful=any(phrase in text for phrase in ("基层锻炼","轮训","考察后备干部","干部交流","本地干部","调干住房","干部下派"))
    displaced=bool(re.search("一律外调|全部调离|一律空降|取消轮训",text))
    known=set(model._rostered_cadre_person_ids(hard))
    people=[]
    for p in (hard.get("personnel_registry") or {}).get("records") or []:
        if (p.get("person_id") in known or p.get("retired") or p.get("exit_status") or p.get("is_player")
            or not p.get("active_roles") or p.get("alive") is False or p.get("coverage_status") not in ("已核准","verified")):
            continue
        if p.get("name") and p.get("age") and 20<=p["age"]<65 and p.get("health") not in ("病休","不适任"):
            people.append(p)
    routes=[]
    effects={}
    for i,(name,a,b,target,check) in enumerate(channels):
        previous=next((v for v in prior.get("routes",[]) if v["name"]==name),{})
        tier=previous.get("tier",1)
        last=tier
        relevant=[v for v in vacancies if (1 if re.search("部[长门]|工业|企业|经济|技术",v["role"]["post"]) else
                   2 if re.search("教育|团|党校",v["role"]["post"]) else 0)==i]
        score=round(sum([comp.get(a,50),comp.get(b,50),comp.get("housing_transfer_capacity",50),
            state.get("readiness_score",50),100-state.get("bottleneck_score",50)])/5
            +(6 if useful else -10 if displaced else 0)+(3 if relevant else 0),1)
        months=previous.get("months",0)+1
        credit=previous.get("credit",0)+(2 if score>=63 else 1 if score>=54 else -1 if score<45 else 0)
        if credit>=3 and months>=2 and tier<4:
            tier+=1
            credit=months=0
            event={2:"转入州和部委一级工作考察",3:"列作司局一级后备人选考察",4:"列入副部长级及相当职务的后备考察范围"}[tier]
        elif credit<=-2:
            tier=max(1,tier-1)
            credit=months=0
            event="暂缓提拔，回原单位复核工作"
        elif relevant:
            event="因职务空缺，调阅原单位鉴定"
        elif score<50:
            event="留任考察，补查调动条件"
        else:
            event=("分期入党校学习","在原系统内交流工作","派往基层实习")[(n+i)%3]
        key=("地方|共和国|党委","工业|企业|经济|运输","大学|学校|共青团|教育")[i]
        nominees=[p["name"] for p in people if re.search(key, str(p.get("portfolio_tags"))+p["active_roles"][0]["post"])]
        important=bool(relevant or (max(last,tier)>=3 and tier!=last) or useful or displaced)
        change=1 if tier>last and tier>=3 else -1 if tier<last else 0
        if change:
            effects[target]=change
        routes.append({"name":name,"basis":check,"tier":tier,"from":last,"event":event,"score":score,
            "months":months,"credit":max(-2,min(3,credit)),"important":important,
            "eligible":nominees if tier>=3 else [],"posts":[v["role"]["post"] for v in relevant],
            "target":target,"delta":change,"channel":((state.get("rows") or [{}]*3)[i].get("channel") if len(state.get("rows") or [])>i else "")})
    return routes,effects


def _reforms(model, hard, previous, n, order, seats, offices):
    # Treat an adopted instruction as a programme of work. A direction to study a merger cannot dissolve the office.
    history=deepcopy(previous.get("reforms",[]))
    current=hard.get("special_resolution_reform_execution_state") or {}
    approved=bool(current.get("effective") and current.get("month_id")==DATE(n))
    registry=hard.get("institution_registry") or {}
    new=[r for r in registry.get("records") or [] if r.get("month_id")==DATE(n) and r.get("created_by_directive_id")
         and r.get("status")!="denied" and r.get("name") and r.get("name") in order]
    ended=[r["name"] for r in registry.get("records") or [] if r.get("denied_month_id")==DATE(n) and r.get("name")]
    changed=[]
    moves={}
    for part in re.split(r"[。；\n]",order):
        match=re.search(r"(?:撤销|撤并|改组|调整|合并|转隶|划转)([^，、。]{3,38}?)(?:的职权|的职责|的分工|的审批权限|的隶属关系|，|$)",part)
        if not match or not (approved or ended) or re.match("(提请|研究|建议|拟|暂缓)",part):
            continue
        old=match[1]
        recipient=re.search(r"(?:移交|改由|划归|并入|交由)([^，。]{2,38}?)(?:承接|办理|接办|负责|，|$)",part)
        if old in ended or old in offices or old.startswith(("苏联","苏共中央")):
            changed.append(old)
            if recipient and recipient[1]!=old and recipient[1] not in ended:
                moves[old]=recipient[1]
    checks={"权限":"权限|职权|职责|分工","安置":"干部安置|人员安置|编制|调配","案卷":"档案|案卷",
            "经费":"经费|预算|拨款","地方衔接":"共和国|地方对应","监督":"检查|监督|复查|复核","专业力量":"专业|技术|业务骨干"}
    def mark(text):
        return [k for k,pattern in checks.items() if re.search(pattern,text)]
    for earlier in history:
        if earlier["name"] in ended and earlier["action"]!="撤销" and not earlier["reviewed"]:
            earlier.update(reviewed=True,finding="原机关已撤销，所余工作移入撤销交接案。")
    for name in _unique(ended+[r["name"] for r in new]+changed):
        if any(x["month"]==n and x["name"]==name for x in history):
            continue
        history.append({"name":name,"month":n,"due":n+3,"to":moves.get(name,""),"specified":mark(order),
                        "action":"撤销" if name in ended else "设立" if any(t["name"]==name for t in new) else "调整职责",
                        "impact":0,"reviewed":False})
    ledger={}
    effect=0
    for row in history:
        if row["to"] or row["action"]=="撤销":
            ledger[row["name"]]=row["to"]
        if row["reviewed"]:
            continue
        if row["month"]<n and row["name"] in order and row["name"] not in ended:
            row["specified"]=_unique(row["specified"]+mark(order))
            more=re.search(re.escape(row["name"])+r"[^。]{0,25}?(?:移交|改由|划归|交由)([^，。]{2,38}?)(?:承接|办理|接办|负责|，|。|$)",order)
            if more:
                row["to"]=ledger[row["name"]]=more[1]
        target=row["to"] or row["name"]
        who,gap,_=_holder(target,seats,hard.get("unfilled_posts") or [],offices)
        missing=[k for k in checks if k not in row["specified"]]
        if gap or "待档案核准" in who:
            missing.append("负责人")
        if row["action"]=="撤销" and not row["to"]:
            missing.append("接办机关")
        row.update({"missing":missing,"officer":who,"reviewed":n>=row["due"]})
        if row["reviewed"]:
            matched=[v for v in previous.get("files",[]) if v["agency"] in {target,row["name"]} and v["start"]>=row["month"]]
            bad=sum(1 for f in matched if f.get("late") or f["status"] in {"执行失败","被抵制","被变形执行"})
            good=sum(1 for f in matched if f["status"]=="按期完成")
            row.update(good=good,bad=bad)
            row["impact"]=1 if not missing and good>bad else -1 if gap or len(missing)>=4 or bad>good else 0
            effect+=row["impact"]
            row["finding"]="办理手续已有简化，准予照办。" if row["impact"]>0 else "工作交接尚有积压，应补报清册。" if row["impact"]<0 else "尚无充分根据断定办理期限已有缩短，继续检查。"
    return history,ledger,max(-2,min(2,effect))


def _event(f,n,status,note):
    f["status"]=status
    f["last"]=n
    events=f.setdefault("events",[])
    if not events or (events[-1]["status"],events[-1]["note"])!=(status,note):
        events.append({"month":n,"status":status,"note":note})
        if len(events)>14:
            f["events"]=events[:3]+events[-11:]


def _follow_files(model,hard,prior,month,directive,order,seats,offices,transfers,reforms,register):
    files=deepcopy(prior.get("files",[]))
    state=hard.get("document_circulation_workflow_state") or {}
    ind=hard.get("union_indicators") or {}
    openings=hard.get("unfilled_posts") or []
    settlement=hard.get("politburo_execution_settlement") or {}
    queue=(hard.get("document_resubmission_drain_state") or {}).get("processed_rows") or []
    caps={r.get("source_document_id"):r for r in settlement.get("formal_resolution_execution_capacity_states") or []}
    doc_rows=(directive.get("politburo_meeting") or {}).get("records") or []
    meeting=bool(doc_rows)
    if not meeting and order:
        ordinary=hard.get("ordinary_directive_execution_settlement") or {}
        blocked=settlement.get("status") in {"blocked_by_politburo","deferred_for_rework"} or ordinary.get("execution_multiplier")==0
        doc_rows=[{"document_id":directive.get("document_id") or "DIR-"+DATE(month),
                   "original_title":directive.get("document_title") or order[:62],
                   "responsible_organs":[directive.get("assignee_institution") or directive.get("primary_execution_institution") or "苏共中央书记处"],
                   "adopted_directive_text":order,"final_decision":"deferred" if blocked else "approved"}]
    fresh=[]
    decisions={d.get("document_id"):d for d in directive.get("document_decisions") or []}
    for i,row in enumerate(doc_rows,1):
        ref=row["document_id"]
        conclusion=(row.get("vote_snapshot") or {}).get("result") or row.get("final_decision")
        voted=bool((row.get("vote_snapshot") or {}).get("full_member_votes"))
        decision=decisions.get(ref) or {}
        authority=bool(model._authorized_order(row) and decision.get("action") not in model._NON_ORDERS)
        agencies=_unique((row.get("responsible_organs") or [])+(row.get("co_execution_agencies") or []))
        wording=(row.get("adopted_directive_text") or decision.get("directive_text") or "").strip()
        remand=conclusion=="returned_for_supplement" or (decision.get("action") in {"supplement","rework"} and conclusion in model._PASSED_ITEMS)
        lead=(agencies[0] if agencies and authority else row.get("submission_agency") or decision.get("petitioner") or "苏共中央书记处")
        lag=2 if conclusion=="returned_for_supplement" else model._parse_resubmission_deadline_lag(wording) or 1
        f={"number":"办字第%d－%d号"%(month,i),"ref":ref,"title":row.get("original_title") or row.get("title") or "会议记录摘录",
           "agency":lead,"others":agencies[1:] if authority else [],"start":month,"due":month+lag,"next":month+1,
           "approved":authority,"vote":voted,"issuer":"苏共中央政治局" if voted else "苏共中央书记处" if meeting else "总书记批示",
           "result":conclusion,"remand":remand,"wording":wording if authority else "",
           "capacity":(caps.get(ref) or {}).get("capacity_score",state.get("capacity_score",50)),
           "grade":"D" if re.search("智能手机|移动互联网|现代社交媒体|无成本|无限财政|立即消除",wording) else
                   ("B" if re.search("试点|逐步|培训|进口",wording) else "A") if meeting else directive.get("feasibility_grade","A"),
           "points":0,"positive":0,"negative":0,"late":False,"effects":[]}
        if authority:
            pending=[g.get("formal_effect_label") or "须经主管机关审定" for g in
                     (hard.get("cadre_seat_constraint_state") or {}).get("procedure_gates") or []
                     if g.get("target_name") and g["target_name"] in wording and g.get("formal_effect_status") in {"pending_formal_confirmation","blocked"}]
            if pending:
                f["personnel_hold"]="。".join(_unique(pending))
        _event(f,month,"未启动" if authority else "退请补报" if remand else "暂缓审议" if conclusion=="deferred" else "未获通过",
               "按会议议定文字登记，交主办机关会同有关机关办理。" if authority and voted else "登记批示，送交主管机关。" if authority
               else "退原呈报机关补送材料，须另行审议。" if remand else "本次不发执行文件。")
        if f["status"] in CLOSED:
            f["next"]=None
        if authority:
            for old in files:
                if old["number"] in wording:
                    if re.search("取代|代替|停止执行|废止|撤销原",wording):
                        _event(old,month,"被同类新文件覆盖","依%s停止原件办理，前已发生的影响留存。"%f["number"])
                    elif re.search("追加批示|续办|另作规定",wording):
                        _event(old,month,"因总书记追加批示转入新阶段","转入%s接续办理。"%f["number"])
                    elif "催办" in wording and old.get("approved") and old["status"] not in CLOSED:
                        old["expedite"]=month
                        _event(old,month,old["status"],"书记处已依%s催办。"%f["number"])
                        continue
                    else:
                        continue
                    old.update(successor=f["number"],next=None)
                    f["predecessor"]=old["number"]
                if old.get("resubmission")==ref:
                    f["predecessor"]=old["number"]
                    old["successor"]=f["number"]
        fresh.append(f)
    files.extend(fresh)
    net=0
    for f in files:
        if f["status"] in CLOSED:
            continue
        if f["remand"]:
            done=next((r for r in queue if r.get("original_document_id")==f["ref"] and r.get("origin_month")==DATE(f["start"])),None)
            if done and done.get("resubmitted_document_id"):
                f.update(resubmission=done["resubmitted_document_id"],next=None)
                report={"faithful":"原机关已补齐修订意见","partial":"已收到部分修订意见","foot_dragging":"来件尚未答复前次所问"}.get(done.get("compliance"),"已另报修订稿")
                _event(f,month,"已重报",report+"。原件未经批准，重报件另行审议。")
            elif month>=f["due"]:
                f.update(late=month>f["due"],next=month+1)
                _event(f,month,"退请补报","尚待补送材料，原议案未付执行。")
            continue
        if not f["approved"]:
            continue
        visited=set()
        while f["agency"] in transfers and f["agency"] not in visited and transfers[f["agency"]]:
            visited.add(f["agency"])
            old=f["agency"]
            f["agency"]=transfers[old]
            _event(f,month,f["status"],"%s未结案卷移交%s。"%(old,f["agency"]))
        agency=f["agency"]
        missing=agency in transfers
        who,gap,grievance=_holder(agency,seats,openings,offices)
        if missing:
            who="接办机关待指定"
        if f.get("officer") and f["officer"]!=who:
            _event(f,month,f["status"],"原由%s经办，现为%s。"%(f["officer"],who))
        f["officer"]=who
        f["staff"]="正职空缺%d个月。"%gap if gap else "经办人员有保留意见。" if grievance>1 else "本月未见另报人事困难。"
        f["fiscal"]="财政负担较重，经费须另核。" if ind.get("财政压力",50)>=65 else "未见单列开支的凭据。"
        f["local"]="地方执行意见尚须查对。" if ind.get("共和国离心风险",40)>55 else "未见共和国另报异议。"
        f["popular"]="须另查群众来信。" if ind.get("群众支持",55)<45 else "未收到专门反映。"
        if f["start"]==month:
            if f.get("personnel_hold"):
                _event(f,month,"未启动",f["personnel_hold"])
            continue
        f.update(late=month>f["due"],next=month+1)
        delay=sum(1 for r in reforms if agency in (r["name"],r["to"]) and r["missing"] and not r["reviewed"])
        score=round(f["capacity"]*.40+ind.get("机关执行率",50)*.25+state.get("capacity_score",50)*.20+
                    (100-state.get("delay_score",50))*.15-min(16,delay*6+max(0,min(6,grievance/3)))-
                    (6 if f["grade"]=="B" else 0)+(5 if f.get("expedite")==month else 0),1)
        adjust,areas=_file_conditions(f,register)
        score+=adjust
        if areas:
            f["local"]="、".join(r["short"] for r in areas)+("方面前已报有困难，须分别查明。" if any(r["cooperation"]<50 for r in areas) else "方面尚须按原定期限具报。")
        if f["grade"]=="D":
            status,note="执行失败","原定要求不具备实行条件，请另具意见报核。"
        elif f.get("personnel_hold"):
            status,note="未启动",f["personnel_hold"]+"。须另作决定。"
        elif missing or gap:
            status,note="未启动" if not f["points"] else "部分完成","调阅原件，接办机关尚未确定。" if missing else "正职待补，限于维持日常事务。"
        elif score<34:
            status,note="被抵制","承办机关尚未按决定办理，请主管机关说明原因。"
        elif score<43 and (any(r["cooperation"]<47 for r in areas) if areas else ind.get("共和国离心风险",40)>55):
            status,note="被变形执行","地方所报办法同原议有出入，退请查正。"
        else:
            f["points"]+=max(8,round(score*(1.8 if re.search("核对|查明|核查|补报|调阅",f["wording"]) else 1.0)))
            if month>=f["due"] and f["points"]>=90 and f["grade"]!="C" and score>=35:
                status="超期完成" if f["late"] else "按期完成"
                note="承办机关已报办理结果，核对原定事项后销号。"
            else:
                status="部分完成" if f["points"]>=45 else "执行中"
                note="已收承办机关初报。尚待会签和复核。" if f["points"]>=45 else "承办机关已收文，正会同有关部门查办。"
        if month-f["due"]>=3 and status not in CLOSED and not (gap or missing):
            status,note="执行失败","屡经检查仍未办妥，须将障碍和责任另报中央。"
        _event(f,month,status,note)
        effect=1 if status=="按期完成" else -1 if status in {"执行失败","被变形执行","被抵制"} or f["late"] else 0
        # Settle each distinct consequence once. The resolution's original policy effect remains separate.
        if effect and not any(x["value"]==effect for x in f["effects"]):
            f["effects"].append({"month":month,"value":effect})
            f["positive" if effect>0 else "negative"]+=1
            net+=effect
        if status in CLOSED:
            f["next"]=None
    return files,max(-2,min(2,net))


def settle(model, candidate, payload):
    hard=candidate["hard_state_candidate"]
    previous=payload.get("previous_state") or {}
    prior=previous.get("departmental_docket") or {}
    n=model._month_ordinal_int(candidate["month_id"])
    directive=payload.get("directive") or {}
    order=model._effective_directive_text(directive)
    seats=_seats(hard)
    offices={x["name"]:x for x in (hard.get("institution_seat_program_state") or {}).get("rows") or [] if x.get("active_for_seat_program")}
    routes,impacts=_mobility(model,hard,prior,n,order,seats)
    changes,transfers,delta=_reforms(model,hard,prior,n,order,seats,offices)
    files,reply=_follow_files(model,hard,prior,n,directive,order,seats,offices,transfers,changes,previous.get("actor_value_register") or {})
    sources={"干部培养":impacts,"机关改组复查":{"机关执行率":delta},"执行情况复查":{"机关执行率":reply}}
    before=dict(hard.get("union_indicators") or {})
    for label,modifiers in sources.items():
        if any(modifiers.values()):
            model._apply_indicator_modifiers_with_source(candidate,modifiers,"departmental_docket",label,
                [{"month_id":DATE(n),"type":label}],("FORM-CADRE-001","FORM-STATE-ORG-002"))
    after=hard.get("union_indicators") or {}
    quarterly=n>=4 and n%3==1
    register={"month":n,"files":files,"routes":routes,"reforms":changes,"quarterly":quarterly,"sources":sources,
              "effects":{k:after[k]-v for k,v in before.items() if k in after and v!=after[k]}}
    if quarterly:
        register["audit"]={"checked":len(files),"open":sum(1 for f in files if f["status"] not in CLOSED),
            "overdue":sum(1 for f in files if f.get("late") and f["status"] not in CLOSED),
            "positive":sum(1 for f in files for x in f["effects"] if x["value"]>0 and x["month"]>n-3),
            "negative":sum(1 for f in files for x in f["effects"] if x["value"]<0 and x["month"]>n-3)}
    hard["departmental_docket"]=register
    candidate["state_delta"]["departmental_docket_summary"]={"month":n,"totals":len(files),"effects":register["effects"]}


def public_register(hard):
    ledger=(hard or {}).get("departmental_docket") or {}
    if not ledger:
        return {},{}
    seats=_seats(hard)
    orgs={r["name"] for r in (hard.get("institution_registry") or {}).get("records") or [] if r.get("status")!="denied" and r.get("name")}
    staffing={"month":ledger["month"],"occupants":[{k:r[k] for k in ("name","post","acting")} for r in seats],
        "vacant":[{"post":r["role"]["post"],"months":r["months"],"duty":r["current_duty"]} for r in hard.get("unfilled_posts") or []],
        "organs":sorted(orgs),"reforms":ledger["reforms"],"effects":ledger["effects"],"sources":ledger["sources"],
        "routes":[{k:v for k,v in r.items() if k not in {"credit","score","months","important"}} for r in ledger["routes"] if r["important"]]}
    docs={"month":ledger["month"],"audit":ledger.get("audit"),"effects":ledger["sources"]["执行情况复查"],
          "rows":[{k:v for k,v in r.items() if k not in {"capacity","points","grade","expedite","effects"}} for r in reversed(ledger["files"])]}
    staffing["profiles"]=_public_profiles(hard)
    return staffing,docs

# Values are game state, never estimates of an historical figure's actual opinions.
_PORTFOLIOS = (
    ("planning","计划","计划|部长会议|经济部"), ("fiscal","财政收支","财政|银行"),
    ("supply","供应","农业|食品|运输|铁道|商业|供应"), ("enterprise","生产","工业|企业|建设"),
    ("party_control","党的工作","市委|州委|监察|检查|党务|书记处"),
    ("personnel","干部工作","组织|干部|中央书记|总务"), ("republic","地方权限","共和国|共产党中央第一书记"),
    ("foreign","对外关系","外交|国际部|对外"), ("glasnost","报刊工作","报》|杂志|宣传|通讯社|塔斯社"),
    ("security","法制和纪律","内务|安全委员会|克格勃|法院|检察"), ("military","国防","国防|军区|参谋"),
    ("social","群众生活","教育|文化|卫生|劳动|社会保障"))
_FOCUS = dict((a,b) for a,b,_ in _PORTFOLIOS)
def _bounds(n,lo=0,hi=100):
    return max(lo,min(hi,n))

def _regions_in(text,regions):
    # Longest names first. Белоруссия must never count as the RSFSR.
    hits=[]
    for key,r in sorted(regions.items(),key=lambda v:-len(v[1]["short"])):
        if r["short"] and r["short"] in text:
            hits.append(key)
            text=text.replace(r["short"],"")
    return hits

def _office_lookup(agency,offices):
    if agency in offices: return agency
    matches=[name for name in offices if _compact(name)==_compact(agency)]
    return matches[0] if len(matches)==1 else ""

def _targets(f,regions):
    return _regions_in(" ".join(str(f.get(k) or "") for k in ("agency","title","wording")),regions)

def _file_conditions(f,register):
    offices=register.get("offices",{})
    regions=register.get("regions",{})
    dest=offices.get(_office_lookup(f["agency"],offices),{})
    areas=[regions[k] for k in _targets(f,regions)]
    # Principal vacancy/acting status is handled by the hard procedural gate.
    office=dest.get("service",55)-55
    regional=sum(r["cooperation"]-55 for r in areas)/max(1,len(areas))
    return round(_bounds(.38*office+.32*regional,-9,7),1),areas

def _realign_cards(model,hard,delta,previous):
    """Keep archival supplemental seats, replace superseded titles from the live register."""
    people=(hard.get("personnel_registry") or {}).get("records") or []
    prior=((previous or {}).get("personnel_registry") or {}).get("records") or []
    def title(t):
        t=re.sub(r"（(?:苏联)?克格勃主席）","",(t or "").replace("国家安全委员会","克格勃"))
        return re.sub(r"^(苏联|苏共中央|苏共|代理|暂代)+","",t).replace("部部长","部长").replace("中央委员会第一书记","中央第一书记")
    def titles(role):
        return [title(t) for t in re.split("[、，]",role.get("post","")) if t]
    def roles(person):
        return person.get("active_roles",[]) if person.get("alive") is not False and not person.get("retired") else []
    current={}
    was={}
    named={}
    for rec in prior+people:
        named[rec["name"]]=rec["person_id"]
    for rec in prior:
        was[rec["person_id"]]={t for role in roles(rec) for t in titles(role)}
    for rec in people:
        for role in roles(rec):
            if role.get("group_id") in {"politburo_members","politburo_candidates"}: continue
            for t in titles(role):
                if t: current.setdefault(t,[]).append((rec,role))
    vacant={title(z["role"]["post"]):z for z in hard.get("unfilled_posts") or []}
    previous_cards={card["office_name"]:card for g in (previous or {}).get("cadre_tables") or []
                    for card in g.get("office_cards") or [] if card.get("office_name")}
    for g in hard.get("cadre_tables") or []:
        for card in g.get("office_cards") or []:
            # Filtering unverified historical slots must not erase a confirmed vacancy during handover.
            existing=card.setdefault("seats",[])
            prior_card=previous_cards.get(card.get("office_name"),{})
            for ix,old in enumerate(prior_card.get("seats") or []):
                if old.get("settled_post") and not any(title(r.get("post"))==title(old.get("post")) for r in existing):
                    existing.insert(min(ix,len(existing)),deepcopy(old))
            changed=False
            for i,seat in enumerate(card.get("seats") or []):
                post=seat.get("post") or seat.get("label") or ""
                t=title(post)
                if not t or len(t)<4: continue
                who=seat.get("person_id") or named.get(seat.get("name"))
                choices=current.get(t,[])
                acting=[pair for pair in choices if pair[1].get("acting")]
                unique=acting if len(acting)==1 else choices
                replacement=unique[0] if len(unique)==1 else None
                departure=(t in was.get(who,set()) and not any(rec["person_id"]==who for rec,_ in choices))
                if t in vacant and not acting: replacement=None
                if not (departure or t in vacant or (replacement and (replacement[1].get("source_transition_id") or seat.get("is_vacant") or seat.get("settled_post")))):
                    continue
                if replacement:
                    person,role=replacement
                    a=bool(role.get("acting"))
                    row={"label":seat.get("label") or post,"post":post,"name":person["name"],"person_id":person["person_id"],
                         "age":person.get("age"),"tenure":role.get("start",""),"is_vacant":False,
                         "status":"代理此职，正式任命另办。" if a else "按现行任命办理交接。" if departure else "在任。",
                         "status_level":"normal","concurrent_posts":[z["post"] for z in roles(person) if t not in titles(z)],
                         "cadre_grievance_delta":person.get("cadre_grievance_delta",0),"agency_execution_delta":person.get("agency_execution_delta",0)}
                else:
                    row=model._vacant_seat(seat.get("label") or post,post,"此职待补。"+vacant.get(t,{}).get("current_duty","请另报人选。"))
                row["settled_post"]=True
                if seat.get("slot_id"): row["slot_id"]=seat["slot_id"]
                card["seats"][i]=row
                changed=True
            if changed:
                card["responsible_summary"]="按本月所列分工承办原交事项。未结文件随职务移交。"
                card["efficiency_note"]="正职待补期间，只办经常事务，须作决定的事项另行呈报。" if any(z.get("is_vacant") and z.get("settled_post") for z in card["seats"]) else "前任已经答复的事项，接任同志应调阅原件查对。"
    if hard.get("cadre_tables") is not None: delta["cadre_tables"]=deepcopy(hard["cadre_tables"])



def settle_actor_values(model,candidate,previous):
    hard=candidate["hard_state_candidate"]
    _realign_cards(model,hard,candidate.setdefault("state_delta",{}),previous)
    prior=(previous or {}).get("actor_value_register") or {}
    month=candidate["month_id"]
    people,offices,regions={}, {}, {}
    names={}
    ledger=hard.get("departmental_docket") or {}
    records=(hard.get("personnel_registry") or {}).get("records") or []
    for r in (hard.get("republic_ledger") or {}).get("entries") or []:
        short=r["name"].split("苏维埃")[0]
        if not short: continue
        comp=r.get("risk_components") or {}
        regions[r["republic_id"]]=dict(short=short,risk=r.get("risk_score") or 0,
            fiscal=comp.get("fiscal_bargain_pressure",0),social=comp.get("mass_mobilization_pressure",0),
            dispute=comp.get("legal_conflict_pressure",0),pending=0,late=0,head="")
    def organ(name):
        return offices.setdefault(name,dict(members=[],vacancies=[],acting=[],pending=0,late=0,returned=0,verified=0))
    # Supplement the registry only with named posts. Do not grant an appointment or a vote.
    # An unambiguous initials + surname match allows two renderings of the same name.
    def initials(name):
        parts=name.split("·")
        return "·".join([x[:1] for x in parts[:-1]]+[parts[-1]]) if len(parts)==3 else name
    canon={}
    for row in records:
        for alias in [row["name"]]+(row.get("aliases") or []):
            if not isinstance(alias,str) or not alias: continue
            names[alias]=row["person_id"]
            canon.setdefault(initials(alias),set()).add(row["person_id"])
    extra={}
    for group in hard.get("cadre_tables") or []:
        for card in group.get("office_cards") or []:
            for seat in card.get("seats") or []:
                name=seat.get("name") or ""
                post=seat.get("post") or seat.get("label") or ""
                if not name or not post or seat.get("is_vacant") or re.search("空缺|待核|待查|待补|未核|不详|暂缺|未列|另定|未定",name): continue
                ids=canon.get(initials(name),set())
                if name not in names and len(ids)==1: names[name]=next(iter(ids))
                if name in names and names[name] not in extra: continue
                key=names[name]=seat.get("person_id") or "seat/"+name
                row=extra.setdefault(key,dict(person_id=key,name=name,age=seat.get("age"),active_roles=[],
                    cadre_grievance_delta=seat.get("cadre_grievance_delta") or 0,agency_execution_delta=seat.get("agency_execution_delta") or 0))
                row["active_roles"].append(dict(post=post,group_id=group["group_id"],acting=bool(re.search("代理|暂代",str(seat.get("status",""))))))
    for row in records+list(extra.values()):
        key=row.get("person_id")
        if not key: continue
        names[row["name"]]=key
        b=row["behavior_state"]={**(row.get("behavior_state") or {}),**model._cadre_behavior_state(row,candidate["year_month"]),"month_id":month}
        before=prior.get("people",{}).get(key,{})
        roles=row.get("active_roles") or []
        if row.get("retired") or row.get("alive") is False or row.get("recommendation_pool_excluded"): roles=[]
        posts=sorted(set(z["post"] for z in roles if z.get("post") and not re.search("待核|待补",z["post"])))
        def normalized(lst):
            return sorted(set(re.sub(r"（(?:苏联)?克格勃主席）","",p.replace("国家安全委员会","克格勃"))for p in lst))
        changed=bool(before and normalized(posts)!=normalized(before["posts"]))
        staff="、".join(posts)
        for post in posts:
            for area in _regions_in(post,regions):
                if "第一书记" in post and "市委" not in post and "州委" not in post:
                    regions[area]["head"]=key
        base=model.POLITBURO_PERSON_MODELS.get(key,{})
        fields=[a for a,_,rx in _PORTFOLIOS if re.search(rx,staff)]
        skills=before.get("experience",{}).copy()
        if not before:
            skills.update({k:min(12,max(1,v)) for k,v in base.get("domain_bias",{}).items() if v>0})
            for k in fields: skills[k]=max(4,skills.get(k,0))
        learning=[k for k in fields if skills.get(k,0)<3]
        for k in fields: skills[k]=min(24,skills.get(k,0)+1)
        focus=next(iter(learning or fields or sorted(skills,key=skills.get,reverse=True)),"")
        pressure=int(row.get("work_pressure_grievance_delta") or 0)
        people[key]=dict(name=row["name"],aliases=[alias for alias,identity in names.items() if identity==key and alias!=row["name"]],
            source="office_card" if key in extra else "registry",posts=posts,changed=changed,active=bool(posts),focus=focus,
            experience=skills,learning=learning,months_in_post=0 if not posts else 1 if changed else before.get("months_in_post",0)+1,
            workload=pressure,grievance=b["cumulative_grievance"],confidence=b["loyalty_to_general_secretary"]-b["loyalty_threshold"],
            risk=b["risk_tolerance"],service_delta=int(row.get("agency_execution_delta") or 0),
            acting=any(z.get("acting")for z in roles),pending=0,late=0,regions=[],offices=[])
    for group in hard.get("cadre_tables") or []:
        cards=group.get("office_cards") or [{"office_name":group["group_name"],"seats":group.get("members",[])}]
        for card in cards:
            name=card.get("office_name")
            if not name: continue
            o=organ(name)
            if group["group_id"]=="republic_subordinate":
                for area in _regions_in(name,regions): regions[area]["capital"]=name
            for seat in card.get("seats") or []:
                key=seat.get("person_id") or names.get(seat.get("name"))
                if not key or key not in people or not people[key]["active"] or seat.get("is_vacant"): continue
                if key not in o["members"]: o["members"].append(key)
                if name not in people[key]["offices"]: people[key]["offices"].append(name)
                if re.search("代理|暂代",str(seat.get("status",""))) and key not in o["acting"]: o["acting"].append(key)
    for name in model.POLITBURO_AGENCY_MODELS:
        agency=model.POLITBURO_AGENCY_MODELS[name]
        if agency.get("name") and not _office_lookup(agency["name"],offices): organ(agency["name"])
    for row in hard.get("institutions") or []:
        if isinstance(row,dict) and row.get("name") and not _office_lookup(row["name"],offices): organ(row["name"])
    for row in (hard.get("institution_seat_program_state") or {}).get("rows") or []:
        if row.get("active_for_seat_program") and row.get("name"):
            o=organ(row["name"])
            o["program_vacancies"]=row.get("vacant_count") or 0
    for r in hard.get("unfilled_posts") or []:
        post=r["role"]["post"]
        for name,o in offices.items():
            if _post_matches(name,post) and post not in o["vacancies"]: o["vacancies"].append(post)
    active=[]
    for f in ledger.get("files",[]):
        if f.get("status") in CLOSED or not f.get("agency"): continue
        name=_office_lookup(f["agency"],offices) or f["agency"]
        o=organ(name)
        targets=_targets(f,regions)
        active.append((name,targets,bool(f.get("late")),names.get(str(f.get("officer","")).split("（")[0])))
        for obj in [o]+[regions[k] for k in targets]:
            obj["pending"]+=1
            obj["late"]+=int(bool(f.get("late")))
        if f.get("remand"): o["returned"]+=1
    for k,r in regions.items():
        if r["head"]: people[r["head"]]["regions"].append(k)
        if not r["head"]:
            r["vacant"]=any("第一书记" in row["role"]["post"] and k in _regions_in(row["role"]["post"],regions)
                              for row in hard.get("unfilled_posts") or [])
        for member in offices.get(r.get("capital"),{}).get("members",[]):
            if k not in people[member]["regions"]: people[member]["regions"].append(k)
    for name,targets,late,officer in active:
        principals={regions[k]["head"] for k in targets}
        if officer: principals.add(officer)
        elif len(offices[name]["members"])==1: principals.update(offices[name]["members"])
        for key in principals:
            if key and people[key]["active"]:
                people[key]["pending"]+=1
                people[key]["late"]+=int(late)
    for key,p in people.items():
        # Track a new caseload even when the named post only exists on a departmental card.
        if p["source"]=="office_card":
            p["workload"]=max([min(o["pending"]+o["late"],6) for o in (offices[n] for n in p["offices"])]+[0])
            p["service_delta"]-=p["workload"]//2
        if not p["focus"]:
            p["focus"]=next((a for a,_,rx in _PORTFOLIOS if re.search(rx,"、".join(p["offices"]))),"")
        p["burden"]=_bounds(p["workload"]+max(0,len(p["offices"])-2)+min(4,p["pending"])+2*p["late"],0,20)
        p["initiative"]=_bounds(round(p["risk"]*.45+25+p["confidence"]*.35-p["burden"]*1.5-5*bool(p["learning"])))
        p["service"]=_bounds(55+p["service_delta"]-4*bool(p["learning"])-2*p["acting"]-min(6,p["late"]*2),20,85)
        p["reserve"]=p["confidence"]<-14 or p["burden"]>=8 or p["initiative"]<35
    for name,o in offices.items():
        team=[people[key] for key in o["members"]]
        o["verified"]=len(team)
        o["gaps"]=max(len(o["vacancies"]),o.get("program_vacancies",0))
        o["service"]=_bounds(round(55+sum(p["service"]-55 for p in team)/max(1,len(team))-
            min(14,o["late"]*2+o["pending"]//3+o["gaps"]*3+o["returned"])),25,85)
    for key,r in regions.items():
        head=people.get(r["head"],{})
        r["cooperation"]=_bounds(round(55+(35-r["risk"])*.6+(head.get("service",55)-55)*.4+
            (offices.get(r.get("capital"),{}).get("service",55)-55)*.25-4*bool(r.get("vacant"))-
            min(10,r["late"]*2+r["pending"]//2)),25,85)
        r["change"]=r["cooperation"]-prior.get("regions",{}).get(key,{}).get("cooperation",r["cooperation"])
    register=dict(month=month,people=people,offices=offices,regions=regions)
    hard["actor_value_register"]=register
    delta=candidate.setdefault("state_delta",{})
    delta["actor_value_register"]=deepcopy(register)
    settled={row["person_id"]:row["behavior_state"] for row in records if row.get("person_id")}
    for row in (delta.get("personnel_registry") or {}).get("records") or []:
        if row.get("person_id") in settled: row["behavior_state"]=deepcopy(settled[row["person_id"]])

def _public_profiles(hard):
    values=hard.get("actor_value_register") or {}
    persons,organs,areas={}, {}, {}
    for key,r in values.get("regions",{}).items():
        problem=max(("fiscal","social","dispute"),key=r.get)
        issue={"fiscal":"预算负担的划分","social":"群众来信所提的生活问题","dispute":"联盟和共和国职权的划分"}[problem]
        change="同上月相比，办理条件有所改善。" if r["change"]>=2 else "同上月相比，办理困难有所增加。" if r["change"]<=-2 else ""
        note=("有%d件过期未报。"%r["late"] if r["late"] else "有%d件须报办理经过。"%r["pending"] if r["pending"] else "未见另列限期答复的事项。")
        if r.get("vacant"): note="第一书记一职待补。"+note
        areas[key]=dict(place=r["short"],issue=issue,holding=r["cooperation"]<50,note=note,
            report=note+change+("请先同共和国方面核对%s。"%issue if r[problem] else ""))
    for name,o in values.get("offices",{}).items():
        note=("尚有%d个职位待补。"%o["gaps"] if o["gaps"] else "")+("已有同志代理职务。" if o["acting"] else "")
        note+=("本月在办%d件，其中%d件过期未报。"%(o["pending"],o["late"]) if o["pending"] else "未见另交限期办理的文件。")
        organs[name]=dict(holding=o["service"]<49,note=note,report=note+("请查明人力调配和交接情形。" if o["service"]<49 else ""))
    for key,p in values.get("people",{}).items():
        if not p["active"]: continue
        work=p["burden"]>=6
        detail=("本月分工有变动，原办事项须逐件交接。" if p["changed"] else "")+("现系代理，任免手续另办。" if p["acting"] else "")
        if p["learning"]: detail+="对新分管的%s尚须熟悉。"%_FOCUS[p["learning"][0]]
        if p["late"]: detail+="本人经办的事项中有%d件尚未按期复文。"%p["late"]
        elif p["pending"]: detail+="本人经办的事项尚有%d件未结。"%p["pending"]
        if work: detail+="兼办事务较多，宜查明能否分交有关同志。"
        if p["grievance"]>=10 and p["confidence"]<0: detail+="对工作安排尚有保留意见，宜个别谈话。"
        persons[p["name"]]=dict(focus=_FOCUS.get(p["focus"],""),learning=bool(p["learning"]),changed=p["changed"],
            grievance="high" if p["grievance"]>=10 else "medium" if p["grievance"]>=4 else "low",
            pressure="transitional" if p["changed"] or p["acting"] else "ordinary" if work else "stable",
            caution=p["reserve"],risk="bold" if p["risk"]>=63 else "careful" if p["risk"]<=42 else "ordinary",
            busy=work,late=p["late"],pending=p["pending"],report=detail,areas=p["regions"],organs=p["offices"])
        for alias in p["aliases"]:
            if "·" in alias: persons.setdefault(alias,persons[p["name"]])
    return dict(people=persons,organs=organs,areas=areas)

