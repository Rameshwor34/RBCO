"""Coordinates are normalized world positions, not measured distances."""

def preset(name, nodes, edges, seed=8):
    return dict(name=name,seed=seed,steps=12,budget=25,policy='Budget-aware',
                nodes=[dict(name=label,type=kind,x=x,y=y,z=z,initial=i==0)
                       for i,(label,kind,x,y,z) in enumerate(nodes)],edges=edges)


mesh = [('Gateway','gateway',-.82,.05,0), ('Agent 01','agent',-.55,.32,-.46),
        ('Agent 02','agent',-.48,-.16,.58), ('Orchestrator','agent',-.16,.06,-.05),
        ('Web API','tool',-.13,.36,-.94), ('Memory','database',-.1,-.29,.9),
        ('Agent 03','agent',.25,.28,-.55), ('Agent 04','agent',.27,-.18,.54),
        ('Data store','database',.65,.25,-.69), ('Vault','vault',.75,.04,.06),
        ('Tool API','tool',.64,-.26,.93)]
links = [[0,1,.14],[0,2,.08],[0,3,.04],[1,3,.12],[2,3,.09],[1,4,.12],[4,6,.1],
         [3,6,.15],[3,7,.11],[3,5,.16],[2,5,.09],[5,7,.13],[6,8,.18],[8,9,.08],
         [7,9,.09],[6,9,.08],[7,10,.14],[10,9,.12],[3,4,.1]]
PRESETS = [preset('Agent mesh',mesh,links),
           preset('Layered pipeline',mesh, [e for i,e in enumerate(links) if i not in (2,5,8,14,15)]),
           preset('Hub and spoke', [mesh[i] for i in (0,3,4,5,6,7,9)],
                  [[0,1,.3],[1,2,.2],[1,3,.12],[1,4,.13],[1,5,.11],[4,6,.09],[5,6,.13]] )]
