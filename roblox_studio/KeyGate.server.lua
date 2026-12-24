-- Place this Script in ServerScriptService in your own Roblox Studio experience.
-- Enable HttpService requests in Game Settings > Security.
-- This is for Roblox Studio / official Roblox APIs, not third-party executors.

local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")

local API_BASE = "https://YOUR-HTTPS-WEALIHUB-API.example"
local KEY_ATTRIBUTE = "WealiHubKey"

local function verifyKey(key)
    if type(key) ~= "string" or #key < 12 or #key > 160 then
        return false
    end

    local ok, response = pcall(function()
        return HttpService:RequestAsync({
            Url = API_BASE .. "/runtime/verify",
            Method = "POST",
            Headers = {
                ["Content-Type"] = "application/json"
            },
            Body = HttpService:JSONEncode({ key = key })
        })
    end)

    if not ok or not response.Success then
        return false
    end

    local decodedOk, decoded = pcall(function()
        return HttpService:JSONDecode(response.Body)
    end)

    return decodedOk and decoded.valid == true
end

-- Call this from your own server-side game logic after securely obtaining
-- a player's key. Never trust a client-side "valid" flag.
local function authorizePlayer(player, submittedKey)
    local valid = verifyKey(submittedKey)
    player:SetAttribute("WealiHubKeyValid", valid)
    return valid
end

_G.WealiHubVerifyKey = verifyKey
_G.WealiHubAuthorizePlayer = authorizePlayer

Players.PlayerRemoving:Connect(function(player)
    player:SetAttribute("WealiHubKeyValid", nil)
end)
