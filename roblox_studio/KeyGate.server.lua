-- Roblox Studio only. Place in ServerScriptService.
-- Enable HttpService requests in Game Settings > Security.
-- Configure API_BASE to your deployed HTTPS wealihub API.

local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local API_BASE = "https://YOUR-HTTPS-WEALIHUB-API.example"
local RECHECK_SECONDS = 60

local remote = ReplicatedStorage:FindFirstChild("WealiHubActivateKey")
if not remote then
    remote = Instance.new("RemoteFunction")
    remote.Name = "WealiHubActivateKey"
    remote.Parent = ReplicatedStorage
end

local activeKeys = {}

local function verifyKey(key)
    if type(key) ~= "string" or #key < 12 or #key > 160 then
        return { valid = false, reason = "invalid_key" }
    end

    local ok, response = pcall(function()
        return HttpService:RequestAsync({
            Url = API_BASE .. "/runtime/verify",
            Method = "POST",
            Headers = { ["Content-Type"] = "application/json" },
            Body = HttpService:JSONEncode({ key = key })
        })
    end)

    if not ok or not response.Success then
        return { valid = false, reason = "service_unavailable" }
    end

    local decodedOk, decoded = pcall(function()
        return HttpService:JSONDecode(response.Body)
    end)
    if not decodedOk or type(decoded) ~= "table" then
        return { valid = false, reason = "bad_response" }
    end
    return decoded
end

remote.OnServerInvoke = function(player, submittedKey)
    local result = verifyKey(submittedKey)
    if result.valid ~= true then
        activeKeys[player.UserId] = nil
        player:SetAttribute("WealiHubAuthorized", false)
        return {
            valid = false,
            reason = result.reason or "invalid_key",
            message = result.reason == "expired" and "Ключ истёк."
                or result.reason == "revoked" and "Ключ отозван."
                or "Ключ недействителен или сервер лицензий недоступен."
        }
    end

    activeKeys[player.UserId] = {
        key = submittedKey,
        expiresAt = result.expires_at,
        checkedAt = os.clock()
    }
    player:SetAttribute("WealiHubAuthorized", true)
    player:SetAttribute("WealiHubExpiresAt", result.expires_at or 0)

    return {
        valid = true,
        expiresAt = result.expires_at,
        serverTime = result.server_time,
        perpetual = result.perpetual == true
    }
end

Players.PlayerRemoving:Connect(function(player)
    activeKeys[player.UserId] = nil
end)

-- Re-check periodically so a developer revocation takes effect during a session.
task.spawn(function()
    while true do
        task.wait(RECHECK_SECONDS)
        for _, player in ipairs(Players:GetPlayers()) do
            local record = activeKeys[player.UserId]
            if record then
                local result = verifyKey(record.key)
                if result.valid ~= true then
                    activeKeys[player.UserId] = nil
                    player:SetAttribute("WealiHubAuthorized", false)
                    player:SetAttribute("WealiHubExpiresAt", 0)
                else
                    player:SetAttribute("WealiHubExpiresAt", result.expires_at or 0)
                end
            end
        end
    end
end)
