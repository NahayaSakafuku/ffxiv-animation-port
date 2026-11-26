# FF14 骨架、Blender 坐标与 XAT

用于骨架合并、FBX/SKLB 往返，以及模型能显示但动画散架或整体朝向错误的情况。
目标是保留所选目标骨架的语义与变换关系；不要求所有项目套用同一组轴设置。

## 验证往返设置

下方模板以 Blender 内置 FBX 导入器、导出器与 XAT 为例。用当前工具转换目标骨架，比较往返后的骨名、索引、父级及静置 T/Q/S。允许四元数 q/−q 等价和合理的浮点舍入误差。已有可用导出设置时，先确认它保存了哪些数据。更换工具或骨架来源时，先用代表性骨骼和绑定数据复核关键关系。

## 原生基准与最终基准分开

“原生骨架”指从目标游戏资源实际取得、尚未进行本项目修改的参考。
“最终基准”指本次模型与动画最终共同使用的骨架，可能包含新增骨骼。

先明确以下对应关系：

- 目标装备实际使用的原生 SKLB 与模型。
- 需要兼容的原生 PAP，以及它的轨道索引、绑定或映射。
- 当前 XAT 中加载的 SKLB 是否已经是自定义版本。
- 源模型、源动画和最终模型各自的骨名、父级、静置姿态。
- 新增骨骼接到哪一根目标骨上，是否继续使用原生动画轨道。

原生文件用于判断原有骨是否被意外改变；最终基准用于生成配套资产。
不要用“模型在 Blender 里看着正常”替代这两种基准。
也不要用另一次导出生成的 FBX 反过来证明原生 SKLB 的数值。
确认文件实际属于哪把武器；另一把武器的原版文件只能作注明来源的参考，不能据此判定目标必须有某根骨或使用其动画。PAP 内的轨道索引本身不能证明游戏将它直接作用到自定义 SKLB 的同号骨；运行时可能经骨名/骨架映射，必须区分 XAT 的同名导入、Havok 绑定和实际游戏映射。

根节点的名字、数量和层级从目标资源核对。
根骨可能名为 `n_root`，具体命名应沿用目标骨架并核对当前转换器的识别规则。

## SKLB 外层动画名单也属于配套数据

SKLB 不只是 Havok 骨架载荷。外层 `hpla` 保存动画层 ID 及每层的骨索引名单；增删、重排骨骼后，应核对名单对当前骨名的含义，以及本次运动骨是否属于适当层。只比较 Havok 的骨名／父子／静置 T/Q/S，或原样复制原版 SKLB 前缀，都可能漏掉这项不匹配。XAT Preserve Compatibility 也不保证同步这些名单。

若预览中各骨链都能播放而游戏只有部分骨链运动，将当前层成员解析为骨名，并检查不动骨链的运动根骨是否被遗漏。格式、诊断顺序和只读脚本见 [SKLB 动画层](sklb-animation-layers.md)。

## 三层坐标信息不能混为一谈

1. **FBX GlobalSettings**：文件声明的 UpAxis、FrontAxis、符号、单位等元数据。
2. **对象矩阵**：Armature 或外层节点的旋转、缩放、父级变换。
3. **骨骼静置矩阵**：每根骨骼相对于父骨的 reference/rest T/Q/S。

Blender 可根据元数据调整外层对象，让同一份 Y-up 数据在 Z-up 场景里竖直显示。
导出器又可能把轴转换写回外层节点；导入器如何消费这些节点决定最终结果。
所以“原 FBX 标注 -Z Forward / Y Up”并不能单独决定重导时该选什么。

检查原始文件数值时，直接解析 FBX 或 SKLB/Havok 数据。
Blender 重新导入后的视觉朝向已经包含自动转换，不再是未经解释的原始数值。
对象显示为零旋转，也不能证明骨骼 rest 或模型空间正确。

正常骨骼本来就有正交的局部坐标轴。
局部轴与父骨、模型主方向不同，或骨骼 roll 非零，都不能单独作为错误判据。
以目标静置矩阵、动画局部变换和实际绑定关系判断，不凭轴颜色修改骨骼。

## 现有场景先校准骨轴，再导出

先读项目交接记录和当前 Armature 的 rest 矩阵，不先选模板。Primary/Secondary Bone Axis 是每骨局部基转换，和 Forward/Up 的场景换轴是两回事。导入时为 X/Y 的场景可以用同一组合配对导出；已经按 Y/X 解释的场景应保留对应组合，不可仅在导出时改 X/Y。

若根骨局部 rest 正常，而子骨位移在转换后随局部骨基一起换轴，检查导出的 Primary/Secondary Bone Axis 是否和当前场景导入设置配对。保留当前对象层级、bone roll 和场景换轴，在测试输出中只改骨轴设置，对比转换后根骨、子骨及蒙皮的累计矩阵。

校准时在独立输出中转换当前场景的骨架，按真实单位和父级计算累计矩阵，与场景应用导出坐标转换后的矩阵核对。对比四元数时允许 q/−q；兼顾位移、缩放、网格绑定，不只把某个骨的欧拉角改成零。必要时做一份旧设置的控制导出，确认它能复现实际错误，再改变输出骨轴。只要已记录的配方与资产指纹仍有效，就复用，不每次重新探测。

## 新建往返工程的两组成对模板

两组模板是成对的导入、制作、导出方式。
不要拿一组的导入设置接另一组的导出设置，再假定它们仍然可逆。
Primary X / Secondary Y 是下面新建场景示例使用的配对设置。已有场景按其实际导入设置校准。

两组共同配置：

- 导入：Automatic Bone Orientation 关闭；Use Pre/Post Rotation 开启。
- 导入、导出：Primary Bone Axis 为 X，Secondary Bone Axis 为 Y。
- 导出：Add Leaf Bones 关闭；Armature FBXNodeType 为 Null。
- 导出：Apply Transform（`bake_space_transform`）关闭。
- 导出：全局缩放为默认值；Apply Unit 开启，Apply Scalings 为 All Local。
- 导出纯骨架时关闭 Bake Animation 和 Use Armature Deform Only。
- 动画导出是否 Bake Animation 及导出哪些 Action，需要按交付内容另行选择。

### A：在 Blender 中竖直制作

适用于原生 FBX 的坐标元数据可信、希望按 Blender 常规视图操作的情况。

```python
# 导入：读取文件元数据
use_manual_orientation = False
automatic_bone_orientation = False
primary_bone_axis = 'X'
secondary_bone_axis = 'Y'
use_prepost_rot = True

# 导出示例：与 -Z Forward / Y Up 的原生 FBX 配对
axis_forward = '-Z'
axis_up = 'Y'
use_space_transform = True
bake_space_transform = False
```

Blender 可能将导入时的坐标转换放在 Armature 对象层，以竖直方向显示骨架。保持该对象变换，导出时使用配对的轴向转换抵消它，再通过 XAT 回读与原生参考核对。若关闭 Use Space Transform，检查导出是否留下额外整体旋转。手动指定的轴需与实际文件元数据一致。

### B：保留原始数值空间制作

适用于需要直接观察、处理原生参考数值，而不要求 Blender 视图中竖直的情况。

```python
# 导入：按 Blender 原生轴解释，不使用文件的朝向声明
use_manual_orientation = True
axis_forward = 'Y'
axis_up = 'Z'
automatic_bone_orientation = False
primary_bone_axis = 'X'
secondary_bone_axis = 'Y'
use_prepost_rot = True

# 导出：保持同一数值空间
axis_forward = 'Y'
axis_up = 'Z'
use_space_transform = True
bake_space_transform = False
```

这组模板没有为原生参考额外添加场景朝向转换。
骨架在 Blender 中可能横放，这是保留数值空间的显示结果。
不要把它手动转成竖直后继续沿用同一组导出设置。
需要竖直制作时，优先使用已配对的模板 A。

两组都不要求改变骨骼静置轴向。
若用户现有场景已经经过其他转换，先识别场景状态，不能仅修改两个下拉框。

## XAT Preserve Compatibility 的确切边界

XAT 的以下行为按当前版本核对。

- `SkeletonInterop.ImportFBX` 从当前传入的 `sklb.HavokData` 获取骨骼列表。
- 勾选 Preserve Compatibility 时，把这个列表作为 `boneOrder` 传给 FBX 转换器。
- 不勾选时不传这份顺序约束；不会自动生成另一份游戏原生基准。
- 当前数据可能已经被上一次成功导入修改，未必仍等于最初从磁盘打开的文件。
- `FbxToHavok::ConvertSkeleton` 要求列表中的每个骨名都存在于输入 FBX。
- 已有骨按该列表输出，从而保持其名称与索引顺序；额外骨追加在后面。
- 缺骨、删骨或改名会触发 “All ordered bones must be present” 错误。
- 转换器重新读取 FBX 的父级和静置 T/Q/S；该开关不保留旧层级或旧 rest pose。
- 实现可能重新设置 `lockTranslation`，若流程依赖该字段，回读确认。

因此，该开关主要维护名称与轨道索引兼容，不能验证轴向、缩放或层级正确。
它也不保证 SKLB 外层 `hpla` 的层成员已经覆盖新增骨或适应重新编号；这部分另按上节检查。
出现 “Found … bones / Could not find bone …” 时，先比较当前 SKLB 名单与输入 FBX 名单。
只含原生骨的 FBX 无法在保留兼容的同时替换一份包含额外自定义骨的当前 SKLB。
测试原生往返应加载对应原生 SKLB；更新自定义骨架应提供当前基准中的全部骨骼。

检查当前 `ConvertAnimation` 实现的同名绑定和根骨排除规则。部分实现硬编码跳过 `n_root`，应结合目标骨架的实际根节点结构判断绑定结果。

## 合并移植骨架时保留什么

目标是原生骨架继续提供既有接口，移植骨架追加需要的可动部件。
不要仅因为源骨轴方向不同，就对整套骨架执行自动定向、重算 roll 或重建骨头。

Ctrl+J 合并前：

- 明确哪些骨属于原生接口，哪些骨来自移植模型。
- 在明确的静置姿态处理父子关系，不把 Pose Mode 当前动作误当作 rest pose。
- 对象数据中的 Rest Position 才是静置显示；第 0 帧不保证是静置姿态。
- 对源网格执行 Alt+P → Clear Parent → Keep Transform，解除旧对象父级并保持世界变换；保留顶点组/权重和原 Armature Modifier，供合并后重指。
- 需要断开源骨旧父级时，在 Edit Mode 清父级并保持骨头空间变换。
- 重新接到目标父骨时保持预期的静置世界矩阵；新局部矩阵由新父级重算。
- 只处理任务需要变更的父级，不为套模板修改原生骨。
- 解决重名；Blender 自动追加的名称后缀会影响同名绑定和顶点组匹配。

执行合并时，先选移植 Armature，最后选原生 Armature，使原生骨架成为 active。
确认 active 对象，而不是仅确认“两个对象都选中了”。
合并会保留 active 对象，其他源 Armature 对象可能被删除。
后续脚本和导出选择应重新获取合并后的对象，不继续使用已失效的源对象引用。
如果被删的外层对象原本也是 XAT 识别的骨节点，它的名字不会自动变成合并骨架内的一根骨；Preserve 名单中需要的节点应检查是否仍存在。

合并后：

- 检查模型 Armature Modifier 指向合并后骨架。
- 检查顶点组名仍对应预期骨名，权重没有因重名或自动后缀指向其他骨。
- 同时核对网格对象矩阵与绑定空间；仅重指 Modifier 不会自动修复空间不一致。
- 不为归零对象显示而应用骨架旋转或缩放，除非已计算并同步维护全部绑定关系。
- 源 Action 不会因为骨架合并就自动合成为目标动画。

如果两套骨架只有对象旋转差异且骨名唯一，可在两套骨架均为 Rest Position 时解除网格父级并保留变换，以原生 Armature 为 active 合并，再将原 Modifier 指向合并后的骨架。用模型世界外形和权重验证结果。复杂约束、非均匀缩放、骨父级和重名情形应按实际绑定核对。

### 可视几何形状转网格的边界

Blender Ctrl+A 菜单的 Visual Geometry to Mesh 会将当前骨骼姿态、形态键混合和修改器求值结果固化到网格。操作后检查顶点组和权重，并留意 Armature Modifier 与可编辑的 Shape Keys 可能被移除。对象矩阵和骨架轴向应单独检查。

因此它适合有意冻结外形的操作，不是合并骨架的必要步骤。若在有姿态的状态烘入顶点后，重新绑定仍施加该姿态的骨架，会双重变形。即便当下看起来正确，新网格基准与 rest/inverse bind 是否配套仍须检查。不要混淆此操作与 Visual Transform 或 Apply Rotation。

## Action、Slot 与最终配套资产

Blender 中同名 Action 可能带自动后缀；以实际数据块和内容辨认，不只看显示名称。
支持 Action Slot 的版本还要检查动画绑定的目标对象与 Slot。
骨名相同不代表对象变换轨道、骨骼轨道或 Slot 已经指向正确骨架。
特别留意 Join 删除源对象后，Action 是否仍挂在存活的目标对象上。

交付时保持以下资产使用同一最终基准：

- 最终模型：网格位置、蒙皮权重与最终静置骨架配套。
- 骨架 FBX：单一 Armature 的完整目标骨架，不是只含一根骨头。
- SKLB：由该最终骨架生成，保留需要兼容的原生骨名和索引。
- 动画 FBX 与 PAP：面向同一骨名、顺序、层级及静置语义。

导出模型或骨架时避免意外烘入当前动作姿态。
检查最终模型中的实际坐标与最终 SKLB，而不只比较两个被 Blender 自动解释过的文件。
若静置正常、变形时散架，优先核对模型绑定空间与骨架 reference space 的一致性。
若所有部件一起转错方向，优先定位外层对象与导出轴转换。
这些是排查入口，不是仅凭视觉就能确认的根因。

## 含缩放的运行时姿态与 XML 往返

非等比缩放时，先验证客户端的局部 T/Q/S 合成规则，并用最终模型蒙皮检查剪切误差。仅在现有参考轴无法满足精度要求时，评估修改参考轴并重做配套 PAP。诊断和修复方法见 [运行时缩放与剪切](runtime-scale-shear.md)。

直接改 Havok tag XML 时，先用原 XML 做小型转换往返，区分内容问题和写出格式问题。若 `toTagFile` 仅在读取 ElementTree 导出的 XML 时报告 `Couldn't load container`，比较声明行。部分解析器只接受双引号声明或无声明 XML，可测试用 `ET.tostring(root, encoding='unicode')` 写出无声明正文，再回读验证。

`vec12` 在该格式中是 12 个 `x` 加 8 位十六进制 float32 位模式的值；可保留原布局并只替换值。注释丢失或文件哈希改变不一定改变数值，是否成功以转换后的载荷回读为准。字段省略可能表示零／默认值，不能把未显式写出的字段误判为结构损坏。
