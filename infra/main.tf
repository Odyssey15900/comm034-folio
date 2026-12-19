variable "subscription_id" { type = string }
variable "tenant_id" { type = string }
variable "location" { default = "germanywestcentral" }
variable "prefix" { default = "comm034-folio" }
variable "schedule" { default = "0 0 */6 * * *" }

resource "azurerm_resource_group" "folio" {
  name     = "rg-${var.prefix}"
  location = var.location
  tags     = { project = "COMM034" }
}
resource "random_id" "suffix" { byte_length = 4 }
resource "random_password" "reader" {
  length  = 24
  special = false
}

locals {
  name = "${var.prefix}-${random_id.suffix.hex}"
  source = setunion(fileset("..", "*.py"), fileset("..", "*.sql"),
    fileset("..", "static/*"), fileset("..", "templates/*"),
  toset(["host.json", "requirements.txt", "infra/publish.py"]))
}

module "data" {
  source = "./data"
  group  = azurerm_resource_group.folio.name
  region = azurerm_resource_group.folio.location
  name   = replace(local.name, "-", "")
}
resource "azurerm_service_plan" "flex" {
  name                = local.name
  resource_group_name = azurerm_resource_group.folio.name
  location            = azurerm_resource_group.folio.location
  os_type             = "Linux"
  sku_name            = "FC1"
}
resource "azurerm_function_app_flex_consumption" "app" {
  name                                           = local.name
  resource_group_name                            = azurerm_resource_group.folio.name
  location                                       = azurerm_resource_group.folio.location
  service_plan_id                                = azurerm_service_plan.flex.id
  runtime_name                                   = "python"
  runtime_version                                = "3.12"
  maximum_instance_count                         = 40
  instance_memory_in_mb                          = 2048
  http_concurrency                               = 4
  https_only                                     = true
  webdeploy_publish_basic_authentication_enabled = false
  storage_container_type                         = "blobContainer"
  storage_container_endpoint                     = module.data.packages
  storage_authentication_type                    = "UserAssignedIdentity"
  storage_user_assigned_identity_id              = module.data.identity
  identity {
    type         = "SystemAssigned, UserAssigned"
    identity_ids = [module.data.identity]
  }
  site_config {
    minimum_tls_version = "1.2"
  }
  app_settings = {
    AzureWebJobsStorage__accountName = module.data.account
    FOLIO_ACCOUNT                    = module.data.account
    FOLIO_CLIENT                     = module.data.client
    FOLIO_PASSWORD                   = random_password.reader.result
    FOLIO_SCHEDULE                   = var.schedule
  }
  depends_on = [module.data]
}

resource "azurerm_role_assignment" "host" {
  scope                            = module.data.storage_id
  role_definition_name             = "Storage Blob Data Owner"
  principal_id                     = azurerm_function_app_flex_consumption.app.identity[0].principal_id
  skip_service_principal_aad_check = true
}

resource "terraform_data" "release" {
  depends_on = [azurerm_role_assignment.host]
  triggers_replace = [
    azurerm_function_app_flex_consumption.app.id,
    sha256(join("", [for f in sort(tolist(local.source)) : filesha256("../${f}")]))
  ]
  lifecycle {
    replace_triggered_by = [azurerm_function_app_flex_consumption.app]
  }
  provisioner "local-exec" {
    command = "python publish.py"
    environment = {
      TARGET_SUB  = var.subscription_id
      TARGET_RG   = azurerm_resource_group.folio.name
      TARGET_APP  = azurerm_function_app_flex_consumption.app.name
      TARGET_HOST = azurerm_function_app_flex_consumption.app.default_hostname
    }
  }
}
output "url" {
  value = "https://${azurerm_function_app_flex_consumption.app.default_hostname}"
}
output "password" {
  value     = random_password.reader.result
  sensitive = true
}
