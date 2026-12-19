variable "group" { type = string }
variable "region" { type = string }
variable "name" { type = string }

resource "azurerm_storage_account" "store" {
  name                            = var.name
  resource_group_name             = var.group
  location                        = var.region
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  min_tls_version                 = "TLS1_2"
  allow_nested_items_to_be_public = false
}
resource "azurerm_storage_container" "bucket" {
  for_each              = toset(["packages", "warehouse"])
  name                  = each.value
  storage_account_id    = azurerm_storage_account.store.id
  container_access_type = "private"
}
resource "azurerm_storage_table" "results" {
  name                 = "Results"
  storage_account_name = azurerm_storage_account.store.name
}
resource "azurerm_user_assigned_identity" "runtime" {
  name                = "id-${var.name}"
  resource_group_name = var.group
  location            = var.region
}
resource "azurerm_role_assignment" "grants" {
  for_each                         = toset(["Storage Blob Data Owner", "Storage Table Data Contributor"])
  scope                            = azurerm_storage_account.store.id
  role_definition_name             = each.value
  principal_id                     = azurerm_user_assigned_identity.runtime.principal_id
  skip_service_principal_aad_check = true
}
output "packages" {
  value = "${azurerm_storage_account.store.primary_blob_endpoint}packages"
}
output "identity" { value = azurerm_user_assigned_identity.runtime.id }
output "client" { value = azurerm_user_assigned_identity.runtime.client_id }
output "account" { value = azurerm_storage_account.store.name }
output "storage_id" { value = azurerm_storage_account.store.id }
