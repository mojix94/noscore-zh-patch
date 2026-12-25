# NosCore GM 指令速查手册

> 基于当前示例服 `NosCore/src/NosCore.Data/CommandPackets/` 自动扫描核对，共 **`47`** 条真实已注册指令（均以 `$` 开头，直接在游戏聊天框输入即可）。

## 使用说明
- **参数标记**：`<必填参数:类型>`、`[可选参数:类型]`。
- **权限等级（`AuthorityType`）**：`Moderator`（版主/低权限可用）＜ `GameMaster`（GM 可用，GM 账号拥有）。
- **未实现指令提示**：当前 `master` 分支源码中**没有**独立的 `$Skill`、`$SpawnNpc`、`$TimeSpace` 或 `$ClearInventory` 指令；SP 卡请用 `$CreateItem`/`$Gift` 发放，SP 点数用 `$SetSpPoint`/`$SetSpAdditionPoint`，定时活动用 `$Event`。
- **常用地图 ID**：`1` 依蘭特村莊（NosVille，`(80, 116)`）、`20` 西克雷姆（Western Krem，`(10, 91)`）、`145` 布洛西德廣場（Port Alveus，`(13, 114)`）、`146` 布洛西德市場、`170` 莫爾塔茲港口、`189` 沙漠飛鷹城、`228` 希魯安。

### 常用枚举值
- **`CharacterClassType`**：`Adventurer` / `Swordsman` / `Archer` / `Mage` / `MartialArtist`
- **`MateType`**：`Pet` / `Partner`
- **`VisualType`**：`Player` / `Npc` / `Monster`
- **`EventType`**：`InstantCombat`、`IceBreaker`、`LandOfDeath`、`TalentArena`、`Act4Ship`、`RainbowBattle`、`MasterArena`、`SheepFarm`、`BushiKingDefence`、`DodgeMeteor`

## 角色属性、等级、职业与外观

| 指令（别名） | 准确语法 | 权限 | 说明 | 实用例子 |
|---|---|---|---|---|
| `$ChangeClass` | `$ChangeClass <ClassType:CharacterClassType> [Name:string?]` | `GameMaster` | 切换职业（`Adventurer`/`Swordsman`/`Archer`/`Mage`/`MartialArtist`），可指定角色名 | `$ChangeClass Swordsman`<br>`$ChangeClass Mage 墨漪` |
| `$ChangeGender` | `$ChangeGender` | `GameMaster` | 切换当前角色性别（男/女互换） | `$ChangeGender` |
| `$SetHairColor` | `$SetHairColor <Color:byte>` | `GameMaster` | 修改当前角色发色编号 | `$SetHairColor 5` |
| `$SetHairStyle` | `$SetHairStyle <Style:byte>` | `GameMaster` | 修改当前角色发型编号 | `$SetHairStyle 1` |
| `$SetHeroLevel`<br>别名: `$HeroLvl` | `$SetHeroLevel <Level:byte> [Name:string?]` | `GameMaster` | 设置英雄等级（HeroLv / Champion Level） | `$SetHeroLevel 60`<br>`$HeroLvl 80 墨漪` |
| `$SetHeroXp` | `$SetHeroXp <Amount:long>` | `GameMaster` | 直接设置当前英雄经验值（HeroXp） | `$SetHeroXp 100000` |
| `$SetJobLevel`<br>别名: `$JLvl` | `$SetJobLevel <Level:byte> [Name:string?]` | `GameMaster` | 设置角色职业等级（JobLv），可指定目标角色名 | `$SetJobLevel 80`<br>`$JLvl 50 墨漪` |
| `$SetJobLevelXp` | `$SetJobLevelXp <Amount:long>` | `GameMaster` | 直接设置当前职业经验值（JobXp） | `$SetJobLevelXp 50000` |
| `$SetLevel`<br>别名: `$Lvl` | `$SetLevel <Level:byte> [Name:string?]` | `GameMaster` | 设置角色战斗等级（`1..255`），可指定其他在线/离线角色名 | `$SetLevel 99`<br>`$Lvl 80 墨漪` |
| `$SetReputation`<br>别名: `$Reputation` | `$SetReputation <Reputation:long> [Name:string?]` | `GameMaster` | 设置角色声望值（Reputation） | `$SetReputation 5000000`<br>`$Reputation 1000000 墨漪` |
| `$Size` | `$Size <VisualType:VisualType> <VisualId:long> <Size:byte>` | `GameMaster` | 调整实体外观缩放大小（`VisualType`: `Player`/`Npc`/`Monster`，`VisualId`: 实体 ID，`Size`: 大小） | `$Size Player 0 15`<br>`$Size Monster 1001 20` |
| `$Speed` | `$Speed <Speed:byte>` | `GameMaster` | 临时调整当前角色移动速度（字节值） | `$Speed 25` |

## 金币与物品发放

| 指令（别名） | 准确语法 | 权限 | 说明 | 实用例子 |
|---|---|---|---|---|
| `$CreateItem` | `$CreateItem <VNum:short> [DesignOrAmount:short?] [Upgrade:byte?]` | `GameMaster` | 向自己背包发放物品；**注意参数语义按物品类型变化**：<br>  - 普通道具/材料/药水：`<VNum> [数量]`（上限 `MaxItemAmount=999`）<br>  - 武器/防具：`<VNum> [稀有度Rare] [强化Upgrade]`<br>  - SP 变身卡（`EquipmentSlot=Sp`）：`<VNum> [强化Upgrade] [外观Design]`<br>  - 礼盒（`BoxEffect`）：`<VNum> [Design] [Rare]`<br>  - 染色物品（`IsColored`）：`<VNum> [Color/Design]`<br>  - 金币类物品会被拒绝（请改用 `$SetGold`） | `$CreateItem 1011 99`<br>`$CreateItem 901 15 0` |
| `$Drop` | `$Drop <VNum:short>` | `GameMaster` | 在自己当前脚下位置直接掉落 1 个指定 `VNum` 的物品 | `$Drop 1011` |
| `$Gift` | `$Gift <VNum:short> <Amount:byte> <Rare:sbyte> <Upgrade:byte> [CharacterName:string?]` | `GameMaster` | 通过包裹（Parcel）给指定角色发送物品（不填 `CharacterName` 则发给自己） | `$Gift 1011 99 0 0`<br>`$Gift 901 1 0 15 墨漪` |
| `$SetBankGold` | `$SetBankGold <Amount:long>` | `GameMaster` | 直接设置银行金币总额（覆盖原值，受 `MaxBankGoldAmount` 约束） | `$SetBankGold 1000000000` |
| `$SetGold`<br>别名: `$Gold` | `$SetGold <Gold:long> [Name:string?]` | `GameMaster` | 直接设置背包金币总额（覆盖原值，受 `MaxGoldAmount` 约束），可指定角色名 | `$SetGold 50000000`<br>`$Gold 10000000 墨漪` |

## SP 技能点与宠物/同伴

| 指令（别名） | 准确语法 | 权限 | 说明 | 实用例子 |
|---|---|---|---|---|
| `$Mate` | `$Mate <VNum:short> <Pet|Partner:MateType> [Level:byte?]` | `GameMaster` | 直接获取宠物或同伴（`MateType`: `Pet` 或 `Partner`，`VNum` 为怪物/NPC 编号，可选等级） | `$Mate 322 Pet 80`<br>`$Mate 318 Partner 80` |
| `$SetSpAdditionPoint` | `$SetSpAdditionPoint <Value:int>` | `GameMaster` | 设置 SP 额外点数（受 `MaxAdditionalSpPoints=1000000` 约束） | `$SetSpAdditionPoint 500000` |
| `$SetSpPoint` | `$SetSpPoint <Value:int>` | `GameMaster` | 设置 SP 普通点数（受 `MaxSpPoints=10000` 约束） | `$SetSpPoint 10000` |

## 传送、地图、频道与刷怪/清怪

| 指令（别名） | 准确语法 | 权限 | 说明 | 实用例子 |
|---|---|---|---|---|
| `$ChangeChannel` | `$ChangeChannel <ChannelNumber:int>` | `GameMaster` | 切换到指定频道编号（`ChannelNumber`） | `$ChangeChannel 1` |
| `$Kill` | `$Kill` | `GameMaster` | 自杀指令（调试复活/死亡流程用） | `$Kill` |
| `$KillMonsters` | `$KillMonsters [Radius:byte?]` | `GameMaster` | 清除周围半径内的存活怪物（默认半径 `5`，范围 `1..15`；**不记录击杀者，不给经验/掉落**） | `$KillMonsters`<br>`$KillMonsters 15` |
| `$Position` | `$Position` | `GameMaster` | 在聊天框显示当前所在 `MapId` 与 `(X, Y)` 坐标 | `$Position` |
| `$SpawnMonster` | `$SpawnMonster <VNum:short> <Count:byte>` | `GameMaster` | 在自己当前位置召唤指定 `VNum` 与数量的怪物 | `$SpawnMonster 1 5` |
| `$Teleport` | `$Teleport [TeleportArgument:string?] [X:short?] [Y:short?]` | `GameMaster` | 传至指定 `MapId`（可选 `X Y` 坐标），或直接传入**在线角色名**传到对方身边 | `$Teleport 1 80 116`<br>`$Teleport 20 10 91` |

## 活动、Buff、特效与状态

| 指令（别名） | 准确语法 | 权限 | 说明 | 实用例子 |
|---|---|---|---|---|
| `$Act4Raid` | `$Act4Raid <morcos|hatus|calvina|berios>` | `GameMaster` | 直接手动开启当前阵营的 Act 4 家族远征（大小写不敏感，也兼容 `calvinas`；开启后远征门出现在 Map `134 (139, 99)`） | `$Act4Raid morcos`<br>`$Act4Raid berios` |
| `$Buff` | `$Buff <CardId:short>` | `GameMaster` | 给自己施加指定 `CardId` 的 Buff/效果 | `$Buff 155` |
| `$Effect` | `$Effect <EffectId:int>` | `GameMaster` | 在自己身上播放指定 `EffectId` 特效 | `$Effect 857` |
| `$Event` | `$Event <EventType:EventType>` | `GameMaster` | 手动触发定时活动（`EventType`: `InstantCombat`/`IceBreaker`/`LandOfDeath`/`TalentArena`/`Act4Ship`/`RainbowBattle`/`MasterArena`/`SheepFarm`/`BushiKingDefence`/`DodgeMeteor`） | `$Event InstantCombat`<br>`$Event LandOfDeath` |
| `$GodMode` | `$GodMode` | `GameMaster` | 切换真无敌开关（免疫战斗伤害、范围扣血与 DoT/毒伤，开启时自动回满 HP/MP 或复活） | `$GodMode` |
| `$Heal` | `$Heal` | `GameMaster` | 清除全部负面 Buff，瞬间回满自身与出战宠物 HP/MP（死亡时直接满状态复活） | `$Heal` |
| `$Hide` | `$Hide` | `GameMaster` | 切换隐身状态（同 `$Invisible`，附加聊天提示） | `$Hide` |
| `$Invisible` | `$Invisible` | `GameMaster` | 切换 GM 隐身状态（开/关） | `$Invisible` |

## 系统公告、维护、风控与调试

| 指令（别名） | 准确语法 | 权限 | 说明 | 实用例子 |
|---|---|---|---|---|
| `$Ban` | `$Ban [Name:string?] <Days(0 = for good):int> [Reason:string?]` | `Moderator` | 封禁指定角色（`Days=0` 表示永久封禁） | `$Ban TestPlayer 7 違規`<br>`$Ban TestPlayer 0` |
| `$BlockExp` | `$BlockExp [Name:string?] <Minutes:int> [Reason:string?]` | `Moderator` | 禁止指定角色在若干分钟内获取经验 | `$BlockExp TestPlayer 60` |
| `$BlockFExp` | `$BlockFExp [Name:string?] <Minutes:int> [Reason:string?]` | `Moderator` | 禁止指定角色在若干分钟内获取家族经验 | `$BlockFExp TestPlayer 60` |
| `$BlockRep` | `$BlockRep [Name:string?] <Minutes:int> [Reason:string?]` | `Moderator` | 禁止指定角色在若干分钟内获取声望 | `$BlockRep TestPlayer 60` |
| `$Help` | `$Help` | `GameMaster` | 列出当前账号权限可用的 GM 指令清单 | `$Help` |
| `$Kick` | `$Kick [Name:string?]` | `Moderator` | 踢下线指定角色（不填默认自己或目标） | `$Kick TestPlayer` |
| `$Mute` | `$Mute [Name:string?] <Minutes:int> [Reason:string?]` | `Moderator` | 禁言指定角色若干分钟 | `$Mute TestPlayer 30 洗版` |
| `$SetMaintenance` | `$SetMaintenance <IsGlobal:bool> <MaintenanceMode:bool> [DelayInSeconds:int?]` | `GameMaster` | 开启/关闭维护模式（`IsGlobal`: 是否全服，`MaintenanceMode`: 是否进入维护，可选倒计时秒数） | `$SetMaintenance true true 60`<br>`$SetMaintenance true false` |
| `$Shout` | `$Shout [Message:string?]` | `Moderator` | 发送全服公告（所有频道可见） | `$Shout 伺服器測試公告` |
| `$ShoutHere` | `$ShoutHere [Message:string?]` | `Moderator` | 仅在当前频道发送公告 | `$ShoutHere 歡迎來到依蘭特` |
| `$Unban` | `$Unban [Name:string?]` | `Moderator` | 解除指定角色的封禁 | `$Unban TestPlayer` |
| `$Unmute` | `$Unmute [Name:string?]` | `Moderator` | 解除指定角色的禁言 | `$Unmute TestPlayer` |
| `$Warn` | `$Warn [Name:string?] [Reason:string?]` | `Moderator` | 给指定角色发送警告记录 | `$Warn TestPlayer 注意言行` |
