-- Roblox Studio only. Place this LocalScript in StarterPlayer > StarterPlayerScripts.
-- Displays an activation window and submits the key to the server for validation.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local player = Players.LocalPlayer
local remote = ReplicatedStorage:WaitForChild("WealiHubActivateKey")

local gui = Instance.new("ScreenGui")
gui.Name = "WealiHubActivation"
gui.ResetOnSpawn = false
gui.Parent = player:WaitForChild("PlayerGui")

local panel = Instance.new("Frame")
panel.Size = UDim2.fromOffset(390, 245)
panel.Position = UDim2.new(0.5, -195, 0.5, -122)
panel.BackgroundColor3 = Color3.fromRGB(17, 26, 43)
panel.BorderSizePixel = 0
panel.Parent = gui

local corner = Instance.new("UICorner")
corner.CornerRadius = UDim.new(0, 14)
corner.Parent = panel

local title = Instance.new("TextLabel")
title.Size = UDim2.new(1, -32, 0, 42)
title.Position = UDim2.fromOffset(16, 14)
title.BackgroundTransparency = 1
title.Text = "wealihub · Активация"
title.TextColor3 = Color3.fromRGB(237, 242, 255)
title.Font = Enum.Font.GothamBold
title.TextSize = 20
title.TextXAlignment = Enum.TextXAlignment.Left
title.Parent = panel

local subtitle = Instance.new("TextLabel")
subtitle.Size = UDim2.new(1, -32, 0, 24)
subtitle.Position = UDim2.fromOffset(16, 57)
subtitle.BackgroundTransparency = 1
subtitle.Text = "Введи лицензионный ключ"
subtitle.TextColor3 = Color3.fromRGB(145, 160, 186)
subtitle.Font = Enum.Font.Gotham
subtitle.TextSize = 13
subtitle.TextXAlignment = Enum.TextXAlignment.Left
subtitle.Parent = panel

local input = Instance.new("TextBox")
input.Size = UDim2.new(1, -32, 0, 42)
input.Position = UDim2.fromOffset(16, 91)
input.BackgroundColor3 = Color3.fromRGB(10, 17, 31)
input.TextColor3 = Color3.fromRGB(237, 242, 255)
input.PlaceholderText = "WH-..."
input.PlaceholderColor3 = Color3.fromRGB(100, 115, 140)
input.Font = Enum.Font.Gotham
input.TextSize = 14
input.ClearTextOnFocus = false
input.Text = ""
input.Parent = panel
local inputCorner = Instance.new("UICorner")
inputCorner.CornerRadius = UDim.new(0, 8)
inputCorner.Parent = input

local activate = Instance.new("TextButton")
activate.Size = UDim2.new(1, -32, 0, 40)
activate.Position = UDim2.fromOffset(16, 145)
activate.BackgroundColor3 = Color3.fromRGB(139, 92, 246)
activate.TextColor3 = Color3.new(1, 1, 1)
activate.Text = "Активировать"
activate.Font = Enum.Font.GothamBold
activate.TextSize = 14
activate.Parent = panel
local buttonCorner = Instance.new("UICorner")
buttonCorner.CornerRadius = UDim.new(0, 8)
buttonCorner.Parent = activate

local status = Instance.new("TextLabel")
status.Size = UDim2.new(1, -32, 0, 38)
status.Position = UDim2.fromOffset(16, 192)
status.BackgroundTransparency = 1
status.Text = "Ожидание ключа"
status.TextColor3 = Color3.fromRGB(145, 160, 186)
status.Font = Enum.Font.Gotham
status.TextSize = 12
status.TextWrapped = true
status.TextXAlignment = Enum.TextXAlignment.Left
status.Parent = panel

local function formatRemaining(seconds)
    seconds = math.max(0, math.floor(seconds))
    local days = math.floor(seconds / 86400)
    local hours = math.floor((seconds % 86400) / 3600)
    local minutes = math.floor((seconds % 3600) / 60)
    return string.format("%d дн. %d ч. %d мин.", days, hours, minutes)
end

activate.MouseButton1Click:Connect(function()
    local key = input.Text:gsub("^%s+", ""):gsub("%s+$", "")
    if key == "" then
        status.Text = "Введи ключ."
        status.TextColor3 = Color3.fromRGB(239, 100, 116)
        return
    end

    activate.Active = false
    activate.Text = "Проверка..."
    status.Text = "Связываемся с сервером лицензий..."
    status.TextColor3 = Color3.fromRGB(145, 160, 186)

    local ok, result = pcall(function()
        return remote:InvokeServer(key)
    end)

    activate.Active = true
    activate.Text = "Активировать"

    if not ok or type(result) ~= "table" then
        status.Text = "Не удалось связаться с сервером. Попробуй позже."
        status.TextColor3 = Color3.fromRGB(239, 100, 116)
        return
    end

    if result.valid ~= true then
        status.Text = result.message or "Ключ недействителен."
        status.TextColor3 = Color3.fromRGB(239, 100, 116)
        return
    end

    if result.perpetual then
        status.Text = "Ключ активирован · бессрочная лицензия"
    else
        local remaining = math.max(0, result.expiresAt - result.serverTime)
        status.Text = "Ключ активирован · осталось " .. formatRemaining(remaining)
    end
    status.TextColor3 = Color3.fromRGB(53, 201, 138)
    activate.Visible = false
    input.Visible = false
    subtitle.Text = "Лицензия подтверждена"

    -- The server remains authoritative and rechecks revocation/expiry periodically.
    task.delay(3, function()
        if gui.Parent then
            gui:Destroy()
        end
    end)
end)
