-- 屏幕上的对话气泡：跟着精灵的屏幕位置走，显示 AI 说的话。
-- 一个常驻的 CanvasPanel（挂在 GameInstance 下、加入根集防止被回收），里面一个 Border + TextBlock，
-- 外加一个名字标签。不接收鼠标/键盘输入。只能在游戏线程调用。
local U = require("util")

local Bubble = {}
Bubble.__index = Bubble

local VIS_COLLAPSED, VIS_HIT_TEST_INVISIBLE = 1, 3

function Bubble.new(cfg)
    return setmetatable({
        cfg = cfg, root = nil, border = nil, text = nil, tag = nil, slot = nil, tagSlot = nil,
        subsystem = nil, font = nil, fontScans = 0, lastText = nil, lastFontKey = nil,
        message = nil, until_ = 0, visible = false, failed = 0,
    }, Bubble)
end

-- 借用游戏里已经在显示中文的字体（HUD 数字字体可能不含汉字）
function Bubble:_refreshFont()
    if U.valid(self.font) then return end
    self.fontScans = self.fontScans + 1
    if self.fontScans % 30 ~= 1 then return end
    local best, bestCount, votes = nil, 0, {}
    local ok, list = pcall(FindAllOf, "TextBlock")
    if not ok or not list then return end
    for i, w in ipairs(list) do
        if i > 400 then break end
        pcall(function()
            if w == self.text or w == self.tag then return end
            local s = w:GetText():ToString()
            for _, cp in utf8.codes(s) do
                if cp >= 0x4E00 and cp <= 0x9FFF then
                    local f = w.Font.FontObject
                    if U.valid(f) then
                        local k = f:GetFullName()
                        local e = votes[k] or { font = f, n = 0 }
                        e.n = e.n + 1
                        votes[k] = e
                        if e.n > bestCount then best, bestCount = e.font, e.n end
                    end
                    break
                end
            end
        end)
    end
    if best then
        self.font = best
        U.log("气泡字体: " .. tostring(best:GetFullName()))
    end
end

function Bubble:_ensure()
    if U.valid(self.root) and U.valid(self.text) and U.valid(self.subsystem) then
        local ok, added = pcall(function() return self.subsystem:IsWidgetAdded(self.root) end)
        if ok and added then return true end
        -- 换图后会被自动移出视口，重新加回去
        local re = pcall(function()
            self.subsystem:AddWidget(self.root, {
                Anchors = { Minimum = { X = 0, Y = 0 }, Maximum = { X = 1, Y = 1 } },
                Offsets = { Left = 0, Top = 0, Right = 0, Bottom = 0 },
                Alignment = { X = 0, Y = 0 }, ZOrder = 880, bAutoRemoveOnWorldRemoved = true })
        end)
        return re
    end
    local lib = U.find("/Script/Engine.Default__SubsystemBlueprintLibrary")
    local subCls = U.find("/Script/UMG.GameViewportSubsystem")
    local instance = require("UEHelpers").GetGameInstance()
    if not (lib and subCls and U.valid(instance)) then return false end
    self.subsystem = lib:GetEngineSubsystem(subCls)
    if not U.valid(self.subsystem) then return false end
    -- RF_Transient | RF_MarkAsRootSet：整个会话常驻，不随地图销毁
    self.root = StaticConstructObject(U.find("/Script/UMG.CanvasPanel"), instance, 0, 0xC0)
    if not U.valid(self.root) then return false end
    self.root:SetVisibility(VIS_HIT_TEST_INVISIBLE)

    self.border = StaticConstructObject(U.find("/Script/UMG.Border"), self.root, FName("SpiritPalBubble"))
    self.text = StaticConstructObject(U.find("/Script/UMG.TextBlock"), self.root, FName("SpiritPalText"))
    self.tag = StaticConstructObject(U.find("/Script/UMG.TextBlock"), self.root, FName("SpiritPalTag"))
    if not (U.valid(self.border) and U.valid(self.text)) then return false end

    self.border:SetVisibility(VIS_HIT_TEST_INVISIBLE)
    pcall(function() self.border:SetBrushColor({ R = 0.04, G = 0.035, B = 0.06, A = 0.78 }) end)
    pcall(function() self.border:SetPadding({ Left = 16, Top = 10, Right = 16, Bottom = 12 }) end)
    pcall(function() self.border:SetContent(self.text) end)
    self.text:SetVisibility(VIS_HIT_TEST_INVISIBLE)
    pcall(function() self.text:SetColorAndOpacity({ SpecifiedColor = { R = 1, G = 0.95, B = 0.86, A = 1 }, ColorUseRule = 0 }) end)
    pcall(function() self.text:SetShadowColorAndOpacity({ R = 0, G = 0, B = 0, A = 0.9 }) end)
    pcall(function() self.text:SetShadowOffset({ X = 1, Y = 1 }) end)
    pcall(function() self.text:SetJustification(0) end)

    self.slot = self.root:AddChildToCanvas(self.border)
    pcall(function()
        self.slot:SetAutoSize(true)
        self.slot:SetAlignment({ X = 0.5, Y = 1.0 })   -- 底部中点对准精灵上方
        self.slot:SetZOrder(2)
    end)
    if U.valid(self.tag) then
        self.tag:SetVisibility(VIS_HIT_TEST_INVISIBLE)
        pcall(function() self.tag:SetColorAndOpacity({ SpecifiedColor = { R = 1, G = 0.84, B = 0.45, A = 0.95 }, ColorUseRule = 0 }) end)
        pcall(function() self.tag:SetShadowColorAndOpacity({ R = 0, G = 0, B = 0, A = 1 }) end)
        pcall(function() self.tag:SetShadowOffset({ X = 1, Y = 1 }) end)
        self.tagSlot = self.root:AddChildToCanvas(self.tag)
        pcall(function() self.tagSlot:SetAutoSize(true); self.tagSlot:SetAlignment({ X = 0.5, Y = 0 }) end)
    end
    self.border:SetVisibility(VIS_COLLAPSED)
    return self:_ensure()
end

function Bubble:say(text, seconds)
    self.message = tostring(text or "")
    local n = U.utf8len(self.message)
    local dur = tonumber(seconds) or 0
    if dur <= 0 then dur = math.max(self.cfg.BubbleMinSeconds, 1.2 + n * 0.22) end
    self.until_ = os.clock() + dur
end

function Bubble:clear() self.message = nil end

function Bubble:_setText(widget, s, size, key)
    if key and self[key] == s then return end
    pcall(function() widget:SetText(FText(s)) end)
    if key then self[key] = s end
end

function Bubble:_applyFont()
    local fkey = (U.addr(self.font) or 0) .. ":" .. self.cfg.BubbleFontSize
    if fkey == self.lastFontKey then return end
    pcall(function()
        local info = self.text.Font
        if U.valid(self.font) then info.FontObject = self.font end
        info.Size = self.cfg.BubbleFontSize
        self.text:SetFont(info)
    end)
    if U.valid(self.tag) then
        pcall(function()
            local info = self.tag.Font
            if U.valid(self.font) then info.FontObject = self.font end
            info.Size = math.max(11, math.floor(self.cfg.BubbleFontSize * 0.7))
            pcall(function() info.OutlineSettings.OutlineSize = 1 end)
            self.tag:SetFont(info)
        end)
    end
    self.lastFontKey = fkey
end

-- 每帧调用。worldPos = 精灵头顶的世界坐标；hidden = 精灵是否隐藏
function Bubble:update(pc, world, worldPos, hidden)
    if not self.cfg.ShowBubble and not self.cfg.ShowNameTag then return end
    local ok, err = pcall(function()
        if not self:_ensure() then return end
        self:_refreshFont()
        self:_applyFont()
        local now = os.clock()
        local showMsg = self.cfg.ShowBubble and self.message and now < self.until_ and not hidden
        local showTag = self.cfg.ShowNameTag and not hidden
        local sx, sy
        if (showMsg or showTag) and worldPos and U.valid(pc) then
            local screen = { X = 0, Y = 0 }
            local projected = pc:ProjectWorldLocationToScreen(worldPos, screen, false)
            if projected == true then
                local layout = U.find("/Script/UMG.Default__WidgetLayoutLibrary")
                local scale = layout and layout:GetViewportScale(world) or 1
                if type(scale) ~= "number" or scale <= 0 then scale = 1 end
                sx, sy = screen.X / scale, screen.Y / scale
            end
        end
        if not sx then showMsg, showTag = false, false end
        if showMsg then
            local wrapped = U.wrap(self.message, self.cfg.BubbleMaxCharsPerLine, 6)
            self:_setText(self.text, wrapped, nil, "lastText")
            self.slot:SetPosition({ X = sx, Y = sy - 18 })
            self.border:SetVisibility(VIS_HIT_TEST_INVISIBLE)
        else
            self.border:SetVisibility(VIS_COLLAPSED)
        end
        if U.valid(self.tag) then
            if showTag then
                self:_setText(self.tag, self.cfg.NameTag or "", nil, "lastTag")
                self.tagSlot:SetPosition({ X = sx, Y = sy + 52 })
                self.tag:SetVisibility(VIS_HIT_TEST_INVISIBLE)
            else
                self.tag:SetVisibility(VIS_COLLAPSED)
            end
        end
    end)
    if not ok then
        self.failed = self.failed + 1
        U.warn("bubble", err)
    end
end

function Bubble:hideAll()
    pcall(function()
        if U.valid(self.border) then self.border:SetVisibility(VIS_COLLAPSED) end
        if U.valid(self.tag) then self.tag:SetVisibility(VIS_COLLAPSED) end
    end)
end

return Bubble
