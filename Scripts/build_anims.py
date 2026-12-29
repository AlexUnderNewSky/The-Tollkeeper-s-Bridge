"""Собирает анимации персонажей в /Game/Anims из поз, заданных кодом.

Запуск: Tools -> Execute Python Script. Паки персонажей должны лежать в Content
(в репозиторий они не идут). Повторный запуск перезаписывает анимации.
"""
import unreal, math
def qm(a,b):
    ax,ay,az,aw=a; bx,by,bz,bw=b
    return (aw*bx+ax*bw+ay*bz-az*by, aw*by-ax*bz+ay*bw+az*bx, aw*bz+ax*by-ay*bx+az*bw, aw*bw-ax*bx-ay*by-az*bz)
def qi(q): return (-q[0],-q[1],-q[2],q[3])
def qv(q,v):
    r=qm(qm(q,(v[0],v[1],v[2],0)),qi(q)); return (r[0],r[1],r[2])
def vadd(a,b): return tuple(x+y for x,y in zip(a,b))
def vsub(a,b): return tuple(x-y for x,y in zip(a,b))
def vmul(a,s): return tuple(x*s for x in a)
def vlen(a): return math.sqrt(sum(x*x for x in a))
def vn(a):
    l=vlen(a) or 1.0; return tuple(x/l for x in a)
def dot(a,b): return sum(x*y for x,y in zip(a,b))
def cross(a,b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
def axis(ax,deg):
    h=math.radians(deg)/2; a=vn(ax); s=math.sin(h); return (a[0]*s,a[1]*s,a[2]*s,math.cos(h))
def between(a,b,w=1.0):
    a=vn(a); b=vn(b); c=cross(a,b); d=max(-1.0,min(1.0,dot(a,b)))
    if vlen(c)<1e-6: return (0,0,0,1)
    return axis(c, math.degrees(math.acos(d))*w)

class Rig:
    def __init__(self, mesh, base=None, base_time=0.0):
        es=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.mesh=unreal.load_asset(mesh); self.skel=self.mesh.skeleton
        a=es.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0,0,8000))
        c=a.skeletal_mesh_component; c.set_skeletal_mesh_asset(self.mesh)
        self.names=[str(c.get_bone_name(i)) for i in range(c.get_num_bones())]
        self.parent={n:str(c.get_parent_bone(n)) for n in self.names}
        cs={}
        for n in self.names:
            t=c.get_socket_transform(n, unreal.RelativeTransformSpace.RTS_COMPONENT)
            q=t.rotation; cs[n]=(t.translation.to_tuple(), (q.x,q.y,q.z,q.w), t.scale3d.to_tuple())
        es.destroy_actor(a)
        self.local={}
        for n in self.names:
            p=self.parent[n]; pos,q,sc=cs[n]
            if p in cs:
                ppos,pq,psc=cs[p]
                lp=qv(qi(pq), vsub(pos,ppos)); lp=(lp[0]/psc[0], lp[1]/psc[1], lp[2]/psc[2])
                self.local[n]=[lp, qm(qi(pq),q), (sc[0]/psc[0],sc[1]/psc[1],sc[2]/psc[2])]
            else: self.local[n]=[pos,q,sc]
        if base:
            anim=unreal.load_asset(base)
            tracks={str(x) for x in unreal.AnimationLibrary.get_animation_track_names(anim)}
            for n in self.names:
                if n in tracks and n!='root':
                    t=unreal.AnimationLibrary.get_bone_pose_for_time(anim, n, base_time, False)
                    q=t.rotation; self.local[n][1]=(q.x,q.y,q.z,q.w)
                    if n=='pelvis': self.local[n][0]=t.translation.to_tuple()
        self.base={n:list(v) for n,v in self.local.items()}
    def reset(self): self.local={n:list(v) for n,v in self.base.items()}
    def cs(self,n):
        p=self.parent[n]; lp,lq,ls=self.local[n]
        if p not in self.local: return (lp,lq,ls)
        pp,pq,ps=self.cs(p)
        return (vadd(pp, qv(pq,(lp[0]*ps[0],lp[1]*ps[1],lp[2]*ps[2]))), qm(pq,lq), (ls[0]*ps[0],ls[1]*ps[1],ls[2]*ps[2]))
    def pos(self,n): return self.cs(n)[0]
    def turn(self,bone,q):
        # rotate a bone by q given in component space
        p=self.parent[bone]; pq=self.cs(p)[1] if p in self.local else (0,0,0,1)
        self.local[bone][1]=qm(qi(pq), qm(q, self.cs(bone)[1]))
    def rot(self,bone,ax,deg): self.turn(bone, axis(ax,deg))
    def aim(self,bone,child,d,w=1.0):
        if w<=0: return
        self.turn(bone, between(vsub(self.pos(child),self.pos(bone)), d, w))
    def drop(self,z,y=0.0,x=0.0):
        # move the hips to component height z
        p=self.pos('pelvis'); target=(p[0]+x, p[1]+y, z)
        par=self.parent['pelvis']; pp,pq,ps=self.cs(par)
        l=qv(qi(pq), vsub(target,pp)); self.local['pelvis'][0]=(l[0]/ps[0],l[1]/ps[1],l[2]/ps[2])
    def reach(self,side,target,pole,w=1.0):
        if w<=0: return
        u,l,h='upperarm_'+side,'lowerarm_'+side,'hand_'+side
        a=self.pos(u); b=self.pos(l); c=self.pos(h)
        L1=vlen(vsub(b,a)); L2=vlen(vsub(c,b))
        t=vadd(c, vmul(vsub(target,c), w))
        d=vsub(t,a); dist=max(abs(L1-L2)+0.5, min(L1+L2-0.5, vlen(d))); dn=vn(d)
        x=(L1*L1-L2*L2+dist*dist)/(2*dist); r=math.sqrt(max(0.0, L1*L1-x*x))
        pn=vn(vsub(pole, vmul(dn, dot(pole,dn))))
        elbow=vadd(a, vadd(vmul(dn,x), vmul(pn,r)))
        self.aim(u,l,vsub(elbow,a)); self.aim(l,h,vsub(vadd(a,vmul(dn,dist)), self.pos(l)))

def write(name, rig, seconds, pose, fps=30):
    path='/Game/Anims/'+name
    n=max(2,int(round(seconds*fps))+1)
    tracks={b:([],[],[]) for b in rig.names}
    for i in range(n):
        rig.reset(); pose(rig, i/float(n-1))
        for b in rig.names:
            p,q,s=rig.local[b]
            tracks[b][0].append(unreal.Vector(*p)); tracks[b][1].append(unreal.Quat(*q)); tracks[b][2].append(unreal.Vector(*s))
    anim=unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None
    if not anim:
        f=unreal.AnimSequenceFactory(); f.set_editor_property('target_skeleton', rig.skel)
        anim=unreal.AssetToolsHelpers.get_asset_tools().create_asset(name,'/Game/Anims',unreal.AnimSequence,f)
    c=anim.get_editor_property('controller')
    c.open_bracket(unreal.Text('pose'), False)
    c.set_frame_rate(unreal.FrameRate(fps,1), False)
    c.set_number_of_frames(unreal.FrameNumber(n-1), False)
    for b in rig.names:
        c.add_bone_curve(b, False)
        c.set_bone_track_keys(b, tracks[b][0], tracks[b][1], tracks[b][2], False)
    c.close_bracket(False)
    unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
    return anim


# ---- hands -----------------------------------------------------------------
def palm_normal(r,s):
    h=r.pos('hand_'+s)
    n=vn(cross(vsub(r.pos('index_01_'+s),h), vsub(r.pos('pinky_01_'+s),h)))
    return vmul(n,-1) if dot(vsub(r.pos('thumb_02_'+s),h),n)<0 else n
def hands(r, l=1.0, rr=None, index_open=0.0):
    for s,amt in (('l',l),('r',l if rr is None else rr)):
        if 'index_01_'+s not in r.local: continue
        n=palm_normal(r,s)
        for finger,k in (('index',0.65),('middle',0.9),('ring',1.1),('pinky',1.25)):
            kk=k*(1.0-index_open) if (finger=='index' and s=='r') else k
            prev=None
            for j,a in ((1,16),(2,30),(3,20)):
                bone='%s_0%d_%s'%(finger,j,s)
                if bone not in r.local: continue
                nxt='%s_0%d_%s'%(finger,j+1,s)
                d=vsub(r.pos(nxt), r.pos(bone)) if nxt in r.local else prev
                if d is None: continue
                prev=d
                r.turn(bone, axis(cross(vn(d),n), a*kk*amt))
        t='thumb_02_'+s
        if t in r.local and 'thumb_03_'+s in r.local:
            d=vn(vsub(r.pos('thumb_03_'+s), r.pos(t)))
            r.turn(t, axis(cross(d,n), 14*amt))
def turn_palm(r,s,direction,w):
    # roll the forearm and wrist so the palm looks the given way
    if w<=0: return
    f=vn(vsub(r.pos('hand_'+s), r.pos('lowerarm_'+s)))
    n=palm_normal(r,s); n=vn(vsub(n, vmul(f,dot(n,f))))
    d=vsub(direction, vmul(f,dot(direction,f)))
    if vlen(d)<1e-3: return
    d=vn(d)
    ang=math.degrees(math.atan2(dot(cross(n,d),f), dot(n,d)))*w
    ang=max(-110.0,min(110.0,ang))
    r.turn('lowerarm_'+s, axis(f, ang*0.55))
    r.turn('hand_'+s, axis(f, ang*0.45))


def foot_flat(r,s,dx=0.0):
    r.aim('foot_'+s,'ball_'+s,(dx,0.86,-0.5))


def DIG(r,t):
    r.drop(52, y=-8)
    r.rot('spine_01',X,-38); r.rot('spine_03',X,-12); r.rot('neck_01',X,22)
    r.aim('thigh_l','calf_l',(0.3,0.95,-0.15)); r.aim('calf_l','foot_l',(0.02,-0.35,-0.94)); foot_flat(r,'l')
    r.aim('thigh_r','calf_r',(-0.25,0.35,-0.9)); r.aim('calf_r','foot_r',(-0.02,-1,-0.1)); r.aim('foot_r','ball_r',(0,-0.3,-0.95))
    s_=math.sin(tau*t*2)
    for s,k in (('l',1),('r',-1)):
        r.aim('upperarm_'+s,'lowerarm_'+s,(0.15*k,0.55+0.15*s_*k,-0.82)); r.aim('lowerarm_'+s,'hand_'+s,(-0.2*k,0.6+0.2*s_*k,-0.75))


# ============================================================================
# Слои живости. Всё периодично на длине петли, поэтому шва нет.
# ============================================================================
X=(1,0,0); Y=(0,1,0); Z=(0,0,1)
tau=2*math.pi
ELF='/Game/Elf_Blacksmith/Mesh/SeparatedMesh/Body/SK_body'; EI='/Game/Elf_Blacksmith/Demo/ThirdPersonIdle'
KN='/Game/Knight2/Mesh/Full/SK_Knight2_skin_3'; KI='/Game/Knight2/Animations/Demo/ThirdPersonIdle'
MA='/Game/Medieval_Assassin_Girl/Meshes/mech_separate/SKM_head'; MI='/Game/Medieval_Assassin_Girl/Demo/anim_MF_Idle'
VK='/Game/Viking/Mesh/SK_Viking'; VI='/Game/Viking/Animations/Anim_Viking_idle1'
MQ='/Game/Characters/Mannequins/Meshes/SKM_Quinn_Simple'; QI='/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle'
WALK='/Game/Medieval_Assassin_Girl/Demo/MF_Walk_Fwd'


def smooth(a, b, t):
    """Плавный разгон и торможение (без рывка в начале и конце)."""
    u = max(0.0, min(1.0, (t - a) / (b - a)))
    return u * u * u * (u * (u * 6 - 15) + 10)


def pulse(t, a, b, c, d):
    return smooth(a, b, t) * (1 - smooth(c, d, t))


class Clock:
    """Секунды внутри петли и периодический шум."""
    def __init__(self, t, seconds):
        self.s, self.len = t * seconds, seconds

    def wave(self, period, phase=0.0):
        k = max(1, int(round(self.len / period)))
        return math.sin(tau * k * self.s / self.len + phase)

    def noise(self, period, seed):
        return (0.6 * self.wave(period, seed * 1.7) + 0.3 * self.wave(period * 0.47, seed * 3.1)
                + 0.1 * self.wave(period * 0.23, seed * 5.3))


def pose_at(rig, anim, t):
    tracks = {str(x) for x in unreal.AnimationLibrary.get_animation_track_names(anim)}
    for n in rig.names:
        if n in tracks and n != 'root':
            b = unreal.AnimationLibrary.get_bone_pose_for_time(anim, n, t, False)
            q = b.rotation
            rig.local[n][1] = (q.x, q.y, q.z, q.w)
            if n == 'pelvis':
                rig.local[n][0] = b.translation.to_tuple()


def turn(r, bone, ax, deg):
    if bone in r.local and abs(deg) > 0.01:
        r.rot(bone, ax, deg)


def head(r, pitch=0.0, yaw=0.0, roll=0.0):
    """Поворот головы делится между шеей и головой, иначе она крутится как на шарнире."""
    for bone, k in (('neck_01', 0.4), ('head', 0.6)):
        turn(r, bone, X, pitch * k)
        turn(r, bone, Z, yaw * k)
        turn(r, bone, Y, roll * k)


def breathe(r, c, amp=1.0, period=4.2):
    w = c.wave(period)
    turn(r, 'spine_02', X, 0.9 * amp * w)
    turn(r, 'spine_03', X, 0.8 * amp * w)
    turn(r, 'clavicle_l', Y, -1.3 * amp * w)
    turn(r, 'clavicle_r', Y, 1.3 * amp * w)
    turn(r, 'neck_01', X, -1.4 * amp * w)


def legs(r, side, target, knee):
    """Двухзвенный IK ноги: стопа остаётся на месте, когда двигается таз."""
    u, l, f = 'thigh_' + side, 'calf_' + side, 'foot_' + side
    a, b, cc = r.pos(u), r.pos(l), r.pos(f)
    L1, L2 = vlen(vsub(b, a)), vlen(vsub(cc, b))
    d = vsub(target, a)
    dist = max(abs(L1 - L2) + 0.5, min(L1 + L2 - 0.05, vlen(d)))
    dn = vn(d)
    x = (L1 * L1 - L2 * L2 + dist * dist) / (2 * dist)
    h = math.sqrt(max(0.0, L1 * L1 - x * x))
    pn = vn(vsub(knee, vmul(dn, dot(knee, dn))))
    mid = vadd(a, vadd(vmul(dn, x), vmul(pn, h)))
    r.aim(u, l, vsub(mid, a))
    r.aim(l, f, vsub(vadd(a, vmul(dn, dist)), r.pos(l)))


def sway(r, c, amp=1.0, period=9.0, seed=1):
    """Перенос веса с ноги на ногу: таз уходит вбок, стопы стоят."""
    feet = {s: (r.cs('foot_' + s)[0], r.cs('foot_' + s)[1]) for s in 'lr'}
    side = c.noise(period, seed) * amp
    p = r.pos('pelvis')
    r.drop(p[2] - 0.7 * abs(side), y=1.0 * c.noise(period * 0.8, seed + 4) * amp, x=2.6 * side)
    turn(r, 'pelvis', Y, -1.8 * side)
    turn(r, 'spine_01', Y, 1.2 * side)
    turn(r, 'spine_03', Y, 0.9 * side)
    for s in 'lr':
        legs(r, s, feet[s][0], (0, 1, 0))
        r.turn('foot_' + s, qm(feet[s][1], qi(r.cs('foot_' + s)[1])))


def look(r, c, amp=1.0, seed=2):
    head(r, pitch=1.8 * c.noise(5.5, seed) * amp, yaw=5.0 * c.noise(8.0, seed + 1) * amp,
         roll=1.6 * c.noise(6.5, seed + 2) * amp)
    turn(r, 'spine_03', Z, 1.5 * c.noise(8.0, seed + 1) * amp)


def nods(r, c, beats):
    """Короткие кивки на ударных словах: быстро вниз, медленнее назад."""
    for at, power in beats:
        w = pulse(c.s, at - 0.22, at, at + 0.04, at + 0.5)
        if w > 0:
            head(r, pitch=-power * w)
            turn(r, 'spine_03', X, -0.18 * power * w)


# ---- жесты -----------------------------------------------------------------
# (плечо, предплечье, куда смотрит ладонь) для ПРАВОЙ руки; левая зеркалится
GESTURES = {
    'explain': ((-0.24, 0.10, -0.96), (0.05, 0.82, 0.14), (0, 0.15, 1)),
    'open':    ((-0.30, 0.06, -0.95), (-0.42, 0.72, 0.05), (0, 0.15, 1)),
    'chest':   ((-0.30, 0.22, -0.92), (0.78, 0.42, 0.46), (0, -1, 0)),
    'point':   ((-0.52, 0.34, -0.78), (-0.55, 0.82, 0.08), (0, 0, -1)),
    'down':    ((-0.26, 0.14, -0.95), (-0.10, 0.80, -0.22), (0, 0, -1)),
    'small':   ((-0.22, 0.04, -0.98), (0.02, 0.62, -0.55), (0, 0.4, 1)),
    'rub':     ((-0.20, 0.30, -0.93), (0.55, 0.78, 0.05), (1, 0, 0)),
}


def mirror(v, k):
    return (v[0] * k, v[1], v[2])


def gesture(r, c, side, name, start, hold, amp=1.0, rise=0.75, fall=1.0):
    """Жест с отставанием суставов: сначала плечо, потом локоть, потом кисть."""
    up, low, palm = GESTURES[name]
    k = 1 if side == 'r' else -1

    def env(lag):
        a = start + lag
        return pulse(c.s, a, a + rise, a + rise + hold, a + rise + hold + fall)

    wu, wl, wh = env(0.0), env(0.09), env(0.2)
    if wh <= 0 and wu <= 0:
        return 0.0
    alive = 0.07 * c.noise(1.6, start)          # в удержании рука не замирает
    beat = 0.10 * pulse(c.s, start + rise, start + rise + 0.18, start + rise + 0.22, start + rise + 0.6)
    arm_up = mirror(up, k)
    arm_low = mirror(low, k)
    arm_low = (arm_low[0] + alive * 0.6, arm_low[1], arm_low[2] + alive - beat)
    turn(r, 'clavicle_' + side, Y, 4.0 * k * wu * amp * (1 if name in ('open', 'point') else 0.4))
    r.aim('upperarm_' + side, 'lowerarm_' + side, arm_up, wu * amp)
    r.aim('lowerarm_' + side, 'hand_' + side, arm_low, wl * amp)
    turn_palm(r, side, mirror(palm, k), wh)
    turn(r, 'hand_' + side, X, 7 * (wl - wh) * amp)        # кисть "догоняет"
    turn(r, 'spine_03', Z, 2.5 * k * wu * amp)
    return wh


def talk_layer(r, c, plan, beats, amp=1.0, rest_hands=0.8):
    """plan: (секунда, жест, рука 'r'/'l'/'b', удержание, сила)."""
    w = {'l': 0.0, 'r': 0.0}
    point = 0.0
    for at, name, side, hold, power in plan:
        for s in ('lr' if side == 'b' else side):
            lag = 0.12 if (side == 'b' and s == 'l') else 0.0    # руки не в унисон
            got = gesture(r, c, s, name, at + lag, hold, amp * power * (0.85 if lag else 1.0))
            w[s] = max(w[s], got)
            if name == 'point':
                point = max(point, got)
        # голова ведёт жест: чуть раньше рук
        lead = pulse(c.s, at - 0.35, at + 0.25, at + hold, at + hold + 1.0)
        turn_to = {'r': -5.0, 'l': 5.0, 'b': 0.0}[side]
        head(r, pitch=2.0 * lead * (1 if name in ('open', 'explain') else -1), yaw=turn_to * lead,
             roll=3.0 * lead * (1 if name in ('open', 'chest') else 0))
    nods(r, c, beats)
    for s in 'lr':
        hands(r, rest_hands * (1 - 0.55 * w[s]) if s == 'l' else 0.0,
              rest_hands * (1 - 0.55 * w[s]) if s == 'r' else 0.0, 0.8 * point)


# ============================================================================
# Позы и петли
# ============================================================================
def sit_ground(r, t):
    r.drop(11)          # таз почти на полу
    r.rot('spine_01',X,14); r.rot('spine_03',X,6); r.rot('neck_01',X,-12); r.rot('head',X,-6)
    r.aim('thigh_l','calf_l',(0.22,1,-0.03)); r.aim('calf_l','foot_l',(0.06,1,-0.01)); r.aim('foot_l','ball_l',(0.35,0.45,0.82))
    r.aim('thigh_r','calf_r',(-0.28,0.75,0.6)); r.aim('calf_r','foot_r',(-0.02,0.78,-0.62)); foot_flat(r,'r',-0.1)
    r.aim('upperarm_r','lowerarm_r',(-0.42,0.18,-0.89)); r.aim('lowerarm_r','hand_r',(0.8,0.58,-0.12))
    r.aim('upperarm_l','lowerarm_l',(0.36,-0.14,-0.92)); r.aim('lowerarm_l','hand_l',(0.14,0.22,-0.97))


def sit_seat(r, variant=0):
    r.drop(56)
    r.rot('spine_01',X,-9); r.rot('spine_03',X,-7); r.rot('neck_01',X,7)
    for s,k in (('l',1),('r',-1)):
        r.aim('thigh_'+s,'calf_'+s,(0.24*k,1,0.02)); r.aim('calf_'+s,'foot_'+s,(0.02*k,0.04,-1)); foot_flat(r,s,0.15*k)
        r.aim('upperarm_'+s,'lowerarm_'+s,(0.27*k,0.34,-0.9)); r.aim('lowerarm_'+s,'hand_'+s,(-0.22*k,0.93,-0.28))


def make(rig, name, target, source, fn, fps=30):
    """Петля на основе живого idle из пака: его мелкие движения остаются под нашими слоями."""
    src = unreal.load_asset(source) if source else None
    seconds = target
    if src:
        length = src.get_play_length()
        seconds = length * max(1, int(round(target / length)))

    def pose(r, t):
        c = Clock(t, seconds)
        if src:
            pose_at(r, src, (t * seconds) % src.get_play_length())
        fn(r, c)

    write(name, rig, seconds, pose, fps)
    done.append('%s %.1f' % (name, seconds))


done = []


# ---- Варга: тяжёлый, скупой, руки низко, смотрит исподлобья -----------------
def varga_base(r, c, amp=1.0):
    sway(r, c, 0.9 * amp, 11.0, 1)
    breathe(r, c, 1.2, 4.6)
    look(r, c, 0.8 * amp, 3)


def varga_idle(r, c):
    varga_base(r, c)
    w = pulse(c.s, 6.0, 7.2, 8.4, 9.8)           # бросает взгляд на мост
    head(r, yaw=24 * w, pitch=-2 * w)
    turn(r, 'spine_03', Z, 6 * w)
    hands(r, 1.0)


def varga_talk(r, c):
    varga_base(r, c, 0.7)
    talk_layer(r, c, [(0.5, 'small', 'r', 1.4, 1.0), (4.2, 'down', 'r', 1.2, 1.0), (8.0, 'open', 'b', 1.3, 0.75),
                      (12.6, 'point', 'r', 1.5, 0.9), (17.2, 'chest', 'r', 1.1, 1.0), (21.0, 'small', 'l', 1.3, 1.0)],
               [(1.5, 6), (2.6, 3), (5.3, 7), (9.1, 5), (11.0, 3), (13.8, 7), (15.6, 4), (18.3, 5), (20.2, 3), (22.4, 6)],
               0.95, 0.9)


# ---- Марта: тревожная, пальцы у пояса, чаще прикладывает руку к груди ------
def marta_base(r, c, amp=1.0):
    sway(r, c, 1.0 * amp, 7.5, 5)
    breathe(r, c, 1.0, 3.6)
    look(r, c, 1.0 * amp, 7)


def marta_idle(r, c):
    marta_base(r, c)
    a = pulse(c.s, 3.0, 4.0, 8.0, 9.2)           # теребит руки
    for s, k in (('l', 1), ('r', -1)):
        r.aim('upperarm_' + s, 'lowerarm_' + s, (0.16 * k, 0.16, -0.97), a)
        r.aim('lowerarm_' + s, 'hand_' + s, (-0.52 * k, 0.82, -0.2 + 0.04 * k * c.noise(1.3, 2)), a)
    head(r, pitch=-5 * a)
    hands(r, 0.9)


def marta_talk(r, c):
    marta_base(r, c, 0.8)
    talk_layer(r, c, [(0.4, 'chest', 'r', 1.3, 1.0), (4.0, 'explain', 'r', 1.4, 1.0), (7.6, 'small', 'b', 1.5, 1.0),
                      (11.6, 'open', 'b', 1.2, 0.85), (15.4, 'explain', 'l', 1.3, 0.9), (18.8, 'chest', 'r', 1.1, 1.0)],
               [(1.3, 4), (2.9, 6), (5.1, 4), (6.3, 3), (8.8, 5), (12.5, 6), (14.1, 3), (16.4, 5), (19.6, 4), (21.3, 3)],
               0.9, 0.6)


# ---- Илко: сидит раненый, дышит тяжело, держится за бок ---------------------
def ilko_base(r, c):
    sit_ground(r, 0)
    breathe(r, c, 1.9, 3.0)
    look(r, c, 0.7, 11)


def ilko_idle(r, c):
    ilko_base(r, c)
    wince = pulse(c.s, 5.0, 5.35, 6.1, 7.4)
    turn(r, 'spine_02', X, -6 * wince)
    head(r, pitch=-8 * wince, roll=5 * wince)
    hands(r, 0.9 + 0.5 * wince)


def ilko_talk(r, c):
    ilko_base(r, c)
    talk_layer(r, c, [(0.8, 'small', 'l', 1.3, 0.8), (4.8, 'explain', 'l', 1.2, 0.8), (9.6, 'point', 'l', 1.1, 0.7),
                      (14.4, 'open', 'l', 1.3, 0.7), (18.6, 'small', 'l', 1.2, 0.8)],
               [(2.0, 5), (3.4, 3), (5.9, 6), (8.2, 3), (10.5, 5), (13.0, 3), (15.6, 6), (17.4, 3), (19.8, 4)], 1.0, 0.9)
    wince = pulse(c.s, 12.0, 12.35, 13.0, 14.0)
    turn(r, 'spine_02', X, -5 * wince)


# ---- стоящие без дела -------------------------------------------------------
def stand(r, c, variant):
    sway(r, c, 1.1, 9.0 if variant == 0 else 12.0, 2 + variant * 3)
    breathe(r, c, 1.1, 4.4 if variant == 0 else 3.9)
    look(r, c, 0.8, 9 + variant)
    a = pulse(c.s, 0.18 * c.len, 0.24 * c.len, 0.34 * c.len, 0.42 * c.len)
    b = pulse(c.s, 0.62 * c.len, 0.68 * c.len, 0.76 * c.len, 0.86 * c.len)
    head(r, yaw=(26 * a - 20 * b) * (1 if variant == 0 else -1))
    turn(r, 'spine_03', Z, (7 * a - 5 * b) * (1 if variant == 0 else -1))
    if variant:
        gesture(r, c, 'l', 'rub', 0.45 * c.len, 1.6, 0.9, 0.9, 1.2)
    hands(r, 0.9)


def guard_seat(r, c, variant):
    sit_seat(r, variant)
    breathe(r, c, 1.1, 4.3 + variant * 0.5)
    look(r, c, 1.1, 13 + variant * 5)
    if variant:
        gesture(r, c, 'r', 'explain', 2.0, 1.1, 0.9)
        gesture(r, c, 'r', 'down', 8.5, 0.9, 0.8)
        nods(r, c, [(3.0, 5), (4.2, 3), (9.4, 4)])
        head(r, yaw=-20 * pulse(c.s, 1.4, 2.4, 4.6, 5.8))
    else:
        nods(r, c, [(5.0, 6), (5.6, 4)])
        head(r, yaw=18 * pulse(c.s, 6.8, 7.8, 9.6, 10.8), pitch=-6 * pulse(c.s, 2.0, 3.0, 4.0, 5.0))
    hands(r, 0.9)


# ---- работа ------------------------------------------------------------------
def chop(r, c):
    p = (c.s % 1.65) / 1.65

    def raise_(q):
        return pulse(q, 0.04, 0.46, 0.54, 0.66)

    def hit_(q):
        return pulse(q, 0.54, 0.66, 0.78, 1.0)

    up, hit = raise_(p), hit_(p)
    up2, hit2 = raise_(p - 0.035), hit_(p - 0.025)      # кисти отстают от плеч
    r.rot('spine_01', X, -8 - 22 * hit + 8 * up)
    turn(r, 'spine_03', X, -5 * hit + 4 * up)
    head(r, pitch=-6 * hit)
    for s, k in (('l', 1), ('r', -1)):
        r.aim('upperarm_' + s, 'lowerarm_' + s, (0.2 * k, 0.55, -0.8)); r.aim('lowerarm_' + s, 'hand_' + s, (-0.5 * k, 0.8, -0.15))
        r.aim('upperarm_' + s, 'lowerarm_' + s, (0.25 * k, 0.35, 0.9), up); r.aim('lowerarm_' + s, 'hand_' + s, (-0.45 * k, -0.35, 0.8), up2)
        r.aim('upperarm_' + s, 'lowerarm_' + s, (0.12 * k, 0.75, -0.65), hit); r.aim('lowerarm_' + s, 'hand_' + s, (-0.35 * k, 0.7, -0.6), hit2)
    breathe(r, c, 1.4, 1.65)
    hands(r, 1.6)


def haul(r, c):
    w = c.wave(2.2, -math.pi / 2)
    pull = 0.5 + 0.5 * w
    side = c.wave(1.1)
    r.rot('spine_01', X, -18 + 10 * pull)
    turn(r, 'spine_03', Z, 5 * side)
    head(r, pitch=4 * pull - 3, yaw=3 * c.noise(3.0, 2))
    for s, k in (('l', 1), ('r', -1)):
        h = 0.5 + 0.5 * side * k
        h2 = 0.5 + 0.5 * c.wave(1.1, -0.35) * k
        r.aim('upperarm_' + s, 'lowerarm_' + s, (0.22 * k, 0.55 + 0.25 * h, -0.8 + 0.45 * h))
        r.aim('lowerarm_' + s, 'hand_' + s, (-0.3 * k, 0.85, -0.2 + 0.6 * h2))
    hands(r, 1.3)


def sweep(r, c):
    s_, lag = c.wave(1.9), c.wave(1.9, -0.45)
    r.rot('spine_01', X, -16 - 2 * abs(s_)); r.rot('spine_03', Z, 14 * s_); r.rot('pelvis', Z, -4 * s_)
    head(r, pitch=-8, yaw=-6 * lag)
    r.aim('upperarm_l', 'lowerarm_l', (0.15 + 0.2 * s_, 0.6, -0.78)); r.aim('lowerarm_l', 'hand_l', (-0.65 + 0.2 * lag, 0.75, 0.05))
    r.aim('upperarm_r', 'lowerarm_r', (-0.3 + 0.2 * s_, 0.25, -0.92)); r.aim('lowerarm_r', 'hand_r', (0.55 + 0.25 * lag, 0.8, -0.25))
    breathe(r, c, 0.8, 2.6)
    hands(r, 1.5)


def dig(r, c):
    DIG(r, (c.s % 2.2) / 2.2)
    breathe(r, c, 1.2, 3.0)
    head(r, yaw=4 * c.noise(2.2, 4))
    hands(r, 1.2)


# ---- охотник чертит знак огня ------------------------------------------------
def hero_rune(rig, name='A_Hero_Rune', seconds=1.6):
    """Левая рука (меч в правой): поднять, обвести круг, толкнуть ладонью вперёд."""
    idle = unreal.load_asset(QI)

    def pose(r, t):
        s = t * seconds
        pose_at(r, idle, 0.0)
        w = smooth(0.0, 0.22, s) * (1 - smooth(1.22, 1.6, s))
        push = smooth(0.92, 1.06, s)
        turn(r, 'spine_02', Z, (10 - 22 * push) * w)        # замах корпусом и доворот
        turn(r, 'spine_03', X, -7 * push * w)
        head(r, pitch=-5 * push * w)
        sh = r.pos('upperarm_l')
        a = tau * smooth(0.22, 0.88, s) + math.pi / 2       # круг начинается сверху
        draw = (sh[0] - 12 + 17 * math.cos(a), sh[1] + 40, sh[2] - 4 + 17 * math.sin(a))
        thrust = (sh[0] - 9, sh[1] + 53, sh[2] - 7)
        target = tuple(d + (p - d) * push for d, p in zip(draw, thrust))
        r.reach('l', target, (0.7, -0.2, -0.7), w)
        turn_palm(r, 'l', (0, 1, 0), push * w)
        hands(r, 1.0 - 0.9 * w, 1.3)
    write(name, rig, seconds, pose, 60)
    done.append('%s %.1f' % (name, seconds))


# ---- охотник выливает склянку на землю ---------------------------------------
def hero_pour(rig, name='A_Hero_Pour', seconds=3.2):
    """Левая рука: вытянуть склянку перед собой, перевернуть, подержать, убрать."""
    idle = unreal.load_asset(QI)

    def pose(r, t):
        s = t * seconds
        pose_at(r, idle, 0.0)
        w = smooth(0.0, 0.7, s) * (1 - smooth(2.6, 3.2, s))
        tip = smooth(0.8, 1.3, s) * (1 - smooth(2.3, 2.7, s))
        sh = r.pos('upperarm_l')
        r.reach('l', (sh[0] - 6, sh[1] + 40, sh[2] - 24), (0.8, -0.3, -0.6), w)
        turn_palm(r, 'l', (-1, 0, -0.3), tip)          # кисть переворачивается внутрь
        head(r, pitch=-14 * w)                         # смотрит, как уходит в землю
        turn(r, 'spine_03', X, -6 * w)
        hands(r, 1.0, 1.3)
    write(name, rig, seconds, pose, 60)
    done.append('%s %.1f' % (name, seconds))


r = Rig(VK, VI)
make(r, 'A_Varga_Idle', 18.0, VI, varga_idle)
make(r, 'A_Varga_Talk', 24.0, VI, varga_talk)
r = Rig(MA, MI)
make(r, 'A_Marta_Idle', 15.0, MI, marta_idle)
make(r, 'A_Marta_Talk', 23.0, MI, marta_talk)
make(r, 'A_Vil_WomanIdle', 14.0, MI, lambda r, c: stand(r, c, 0))
make(r, 'A_Vil_Sweep', 3.8, None, sweep)
make(r, 'A_Vil_Dig', 4.4, None, dig)
r = Rig(ELF, EI)
make(r, 'A_Ilko_Sit', 12.0, None, ilko_idle)
make(r, 'A_Ilko_Talk', 22.0, None, ilko_talk)
r = Rig(KN, KI)
make(r, 'A_Guard_Sit', 12.0, None, lambda r, c: guard_seat(r, c, 0))
make(r, 'A_Guard_Sit2', 13.0, None, lambda r, c: guard_seat(r, c, 1))
make(r, 'A_Vil_Sit', 14.0, None, lambda r, c: guard_seat(r, c, 1))
make(r, 'A_Vil_Chop', 4.95, None, chop)
make(r, 'A_Vil_Haul', 4.4, None, haul)
make(r, 'A_Vil_Dig_M', 4.4, None, dig)
make(r, 'A_Stand_1', 18.0, KI, lambda r, c: stand(r, c, 0))
make(r, 'A_Stand_2', 22.0, KI, lambda r, c: stand(r, c, 1))
hero_rune(Rig(MQ, QI))
hero_pour(Rig(MQ, QI))
unreal.log('\n'.join(done))
